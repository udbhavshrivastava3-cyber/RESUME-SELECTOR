"""Hybrid resume-job matching engine.

overall = W_sem*semantic + W_skill*skill + W_exp*experience + W_edu*education + W_proj*project
(weights configurable via env; see settings). All sub-scores 0-100.
"""
import asyncio
import numpy as np

from app.config.settings import settings
from app.ml import feature_engineering as fe
from app.ml.similarity import cosine_similarity, semantic_to_score
from app.services.embedding_service import content_hash, embedding_service


class MatchingService:
    def _weights(self) -> dict:
        return {
            "semantic": settings.MATCH_SEMANTIC_WEIGHT,
            "skill": settings.MATCH_SKILL_WEIGHT,
            "experience": settings.MATCH_EXPERIENCE_WEIGHT,
            "education": settings.MATCH_EDUCATION_WEIGHT,
            "project": settings.MATCH_PROJECT_WEIGHT,
        }

    # ------------------------------------------------------------- embeddings
    async def get_or_create_job_embedding(self, db, job: dict) -> list:
        """Embed job description once; cache in Mongo keyed by content hash."""
        text = self._job_embedding_text(job)
        h = content_hash(text)
        cached = job.get("embedding")
        if cached and job.get("content_hash") == h:
            return cached
        emb = await asyncio.to_thread(embedding_service.encode_texts, [text])
        vector = emb[0].tolist()
        await db.jobs.update_one(
            {"_id": job["_id"]},
            {"$set": {"embedding": vector, "content_hash": h,
                      "embedding_backend": embedding_service.backend}},
        )
        return vector

    async def get_or_create_resume_embedding(self, db, resume: dict) -> list:
        text = self._resume_embedding_text(resume)
        h = content_hash(text)
        cached = resume.get("embedding")
        if cached and resume.get("content_hash") == h:
            return cached
        emb = await asyncio.to_thread(embedding_service.encode_texts, [text])
        vector = emb[0].tolist()
        await db.resumes.update_one(
            {"_id": resume["_id"]},
            {"$set": {"embedding": vector, "content_hash": h,
                      "embedding_backend": embedding_service.backend}},
        )
        return vector

    @staticmethod
    def _job_embedding_text(job: dict) -> str:
        parts = [
            job.get("title", ""),
            job.get("description", ""),
            "Required skills: " + ", ".join(job.get("required_skills", [])),
            "Preferred skills: " + ", ".join(job.get("preferred_skills", [])),
            f"Experience: {job.get('experience_required', '')}",
            f"Education: {job.get('education_required', '')}",
        ]
        return ". ".join(p for p in parts if p and not p.endswith(": "))

    @staticmethod
    def _resume_embedding_text(resume: dict) -> str:
        parsed = resume.get("parsed") or {}
        parts = [
            parsed.get("summary", "") or "",
            parsed.get("years_of_experience") and f"{parsed['years_of_experience']} years of experience" or "",
            "Skills: " + ", ".join(parsed.get("skills", [])),
            "Education: " + "; ".join(
                f"{e.get('degree', '')} {e.get('university', '')}" for e in parsed.get("education", [])
            ),
            "Experience: " + "; ".join(
                f"{e.get('title', '')} at {e.get('company', '')}" for e in parsed.get("experience", [])
            ),
            "Projects: " + "; ".join(
                f"{p.get('name', '')}: {p.get('description', '')}" for p in parsed.get("projects", [])
            ),
        ]
        return ". ".join(p for p in parts if p)

    # -------------------------------------------------------------- screening
    async def screen_resume(self, db, resume: dict, job: dict) -> dict:
        """Produce the full screening result for one resume vs one job."""
        parsed = resume.get("parsed") or {}
        resume_text = resume.get("extracted_text") or ""
        job_text = job.get("description") or ""

        # --- semantic similarity (embeddings cached in Mongo) ---
        resume_vec = await self.get_or_create_resume_embedding(db, resume)
        job_vec = await self.get_or_create_job_embedding(db, job)
        sem_sim = cosine_similarity(resume_vec, job_vec)
        semantic_score = semantic_to_score(sem_sim)

        # --- skill overlap ---
        skill_score, matched, missing, additional, gap = fe.skill_overlap_score(
            parsed.get("skills", []),
            job.get("required_skills", []),
            job.get("preferred_skills", []),
        )

        # --- experience / education / project / cert / keyword ---
        exp_score, req_years = fe.experience_score(
            parsed.get("years_of_experience"), job.get("experience_required", "")
        )
        edu_score = fe.education_score(parsed.get("education", []), job.get("education_required", ""))
        proj_score = fe.project_score(parsed.get("projects", []), resume_text, job_text)
        cert_score = fe.certification_score(
            parsed.get("certifications", []), job.get("education_required", ""), job_text
        )
        kw_score = fe.keyword_score(resume_text, f"{job.get('title', '')} {job_text}")

        # --- hybrid weighted score ---
        w = self._weights()
        overall = (
            w["semantic"] * semantic_score
            + w["skill"] * skill_score
            + w["experience"] * exp_score
            + w["education"] * edu_score
            + w["project"] * proj_score
        )
        overall = round(min(100.0, max(0.0, overall)), 1)

        breakdown = {
            "skillsMatch": round(skill_score),
            "experienceMatch": round(exp_score),
            "educationMatch": round(edu_score),
            "projectRelevance": round(proj_score),
            "certificationRelevance": round(cert_score),
            "keywordMatch": round(kw_score),
        }

        reasoning, strengths, weaknesses = self._explain(
            matched, missing, additional, semantic_score, skill_score,
            exp_score, edu_score, proj_score, req_years, parsed,
        )

        result = {
            "scores": {
                "overall": overall,
                "semantic": round(semantic_score, 1),
                "skill": round(skill_score, 1),
                "experience": round(exp_score, 1),
                "education": round(edu_score, 1),
                "project": round(proj_score, 1),
                "keyword": round(kw_score, 1),
                "certification": round(cert_score, 1),
            },
            "breakdown": breakdown,
            "skills": {
                "matched": matched,
                "missing": missing,
                "additional": additional[:12],
            },
            "skill_gap_percent": gap,
            "strengths": strengths,
            "weaknesses": weaknesses,
            "explainable_reasoning": reasoning,
            "recommendation": self.recommendation_for(overall),
            "engine": f"hybrid-ml ({embedding_service.info()['backend']})",
        }
        return result

    # ----------------------------------------------------------- explanations
    def _explain(
        self, matched, missing, additional, sem, skill, exp, edu, proj, req_years, parsed
    ) -> tuple:
        reasoning, strengths, weaknesses = [], [], []
        name = parsed.get("name") or "The candidate"

        if skill >= 80 and matched:
            reasoning.append({
                "type": "positive",
                "title": "High Core Skill Overlap",
                "description": f"Candidate possesses {len(matched)} of the required technical skills"
                + (f" including {', '.join(matched[:4])}" if matched else "") + ".",
            })
            strengths.append(f"Strong coverage of required skills ({len(matched)} matched).")
        elif skill >= 50:
            reasoning.append({
                "type": "neutral",
                "title": "Partial Skill Coverage",
                "description": f"Matches {len(matched)} required skills; missing: {', '.join(missing[:5])}.",
            })
        elif missing:
            reasoning.append({
                "type": "negative",
                "title": "Key Skills Missing",
                "description": f"No evidence for {len(missing)} required skills: {', '.join(missing[:5])}.",
            })
            weaknesses.append("Missing several core skills required for the role.")

        if matched:
            strengths.append(f"Matched skills: {', '.join(matched[:6])}.")
        if missing:
            weaknesses.append(f"Skill gaps: {', '.join(missing[:6])}.")
        if additional:
            reasoning.append({
                "type": "positive",
                "title": "Bonus Skills",
                "description": f"Brings additional relevant skills: {', '.join(additional[:6])}.",
            })

        if req_years is not None:
            years = parsed.get("years_of_experience")
            if years is not None and years >= req_years:
                reasoning.append({
                    "type": "positive",
                    "title": "Meets Experience Baseline",
                    "description": f"{years} years of experience vs {int(req_years)}+ required.",
                })
                strengths.append(f"{years} years of experience meets the {int(req_years)}+ year bar.")
            elif years is not None:
                reasoning.append({
                    "type": "negative",
                    "title": "Experience Below Requirement",
                    "description": f"{years} years of experience vs {int(req_years)}+ required.",
                })
                weaknesses.append(f"Experience ({years} yrs) is below the {int(req_years)}+ year requirement.")
            else:
                reasoning.append({
                    "type": "neutral",
                    "title": "Experience Not Stated",
                    "description": "Resume does not clearly state total years of experience.",
                })

        if edu >= 100:
            reasoning.append({
                "type": "positive",
                "title": "Educational Alignment",
                "description": "Highest degree meets or exceeds the education requirement.",
            })
        elif edu < 65:
            reasoning.append({
                "type": "neutral",
                "title": "Educational Variance",
                "description": "Highest degree is below the stated education requirement.",
            })

        if proj >= 75:
            reasoning.append({
                "type": "positive",
                "title": "Strong Project Relevance",
                "description": "Resume projects align closely with the job description.",
            })
            strengths.append("Relevant project work aligned with this role.")
        elif proj < 50:
            reasoning.append({
                "type": "neutral",
                "title": "Limited Project Evidence",
                "description": "Few or no projects in the resume relate directly to this job description.",
            })

        if sem >= 60:
            strengths.append("Resume content is strongly aligned with the job description overall.")
        if not strengths:
            strengths.append("Some relevant background present; review recommended.")
        if not weaknesses:
            weaknesses.append("No major gaps identified by automated screening.")
        return reasoning, strengths, weaknesses

    # ------------------------------------------------------------ verdicts
    def recommendation_for(self, score: float) -> str:
        if score >= settings.THRESHOLD_STRONGLY_RECOMMEND:
            return "Strongly Recommended"
        if score >= settings.THRESHOLD_RECOMMEND:
            return "Recommended for Interview"
        if score >= settings.THRESHOLD_REVIEW:
            return "Review"
        return "Not Recommended"


matching_service = MatchingService()
