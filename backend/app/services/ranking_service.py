"""Ranking service: batch screening + candidate pipeline upsert."""
import asyncio
from datetime import datetime, timezone

from app.ml.ranking import RECOMMENDATION_TO_STATUS, rank_results
from app.services.matching_service import matching_service
from app.services.skill_extractor import SkillExtractor

_skill_extractor = SkillExtractor()


def _serialize(doc: dict) -> dict:
    doc = dict(doc)
    doc["id"] = str(doc.pop("_id"))
    for key in ("created_at", "updated_at", "applied_date"):
        if isinstance(doc.get(key), datetime):
            doc[key] = doc[key].isoformat()
    return doc


def _now() -> datetime:
    return datetime.now(timezone.utc)


class RankingService:
    async def screen_all_for_job(self, db, job: dict, resume_ids: list = None) -> list:
        """Screen every resume (or a subset) against a job, then rank.

        Creates/updates candidates and screening_results, returns ranked list.
        """
        query = {}
        if resume_ids:
            from bson import ObjectId

            query["_id"] = {"$in": [ObjectId(r) for r in resume_ids]}
        resumes = await db.resumes.find(query).to_list(length=500)

        results = []
        for resume in resumes:
            screen = await matching_service.screen_resume(db, resume, job)
            results.append({
                "resume_id": str(resume["_id"]),
                "resume": resume,
                "scores": screen["scores"],
                "screen": screen,
            })

        ranked = rank_results(results)

        out = []
        for r in ranked:
            resume = r["resume"]
            screen = r["screen"]
            parsed = resume.get("parsed") or {}
            recommendation = screen["recommendation"]
            status = RECOMMENDATION_TO_STATUS.get(recommendation, "Screening")

            now = _now()
            candidate_doc = {
                "resume_id": r["resume_id"],
                "job_id": str(job["_id"]),
                "name": parsed.get("name") or resume.get("original_name", "Unknown Candidate"),
                "email": parsed.get("email", ""),
                "phone": parsed.get("phone", ""),
                "location": parsed.get("location", ""),
                "job_title": job.get("title", ""),
                "years_of_experience": parsed.get("years_of_experience"),
                "education": _highest_degree(parsed.get("education", [])),
                "current_company": (parsed.get("companies") or [None])[0],
                "current_role": (parsed.get("job_titles") or [None])[0],
                "match_score": screen["scores"]["overall"],
                "status": status,
                "updated_at": now,
            }
            existing = await db.candidates.find_one(
                {"resume_id": r["resume_id"], "job_id": str(job["_id"])}
            )
            if existing:
                # Preserve explicit recruiter decisions (Interviewed etc.)
                if existing.get("status") in ("Interviewed",):
                    candidate_doc["status"] = "Interviewed"
                candidate_doc["created_at"] = existing.get("created_at", now)
                await db.candidates.update_one(
                    {"_id": existing["_id"]}, {"$set": candidate_doc}
                )
                candidate_id = existing["_id"]
            else:
                candidate_doc["created_at"] = now
                candidate_doc["applied_date"] = now
                candidate_doc["created_by"] = job.get("created_by")
                insert = await db.candidates.insert_one(candidate_doc)
                candidate_id = insert.inserted_id

            sr_doc = {
                "job_id": str(job["_id"]),
                "resume_id": r["resume_id"],
                "candidate_id": str(candidate_id),
                "candidate_name": candidate_doc["name"],
                "job_title": job.get("title", ""),
                "scores": screen["scores"],
                "breakdown": screen["breakdown"],
                "skills": screen["skills"],
                "skill_gap_percent": screen["skill_gap_percent"],
                "strengths": screen["strengths"],
                "weaknesses": screen["weaknesses"],
                "explainable_reasoning": screen["explainable_reasoning"],
                "recommendation": recommendation,
                "engine": screen["engine"],
                "rank": r["rank"],
                "updated_at": now,
            }
            await db.screening_results.update_one(
                {"job_id": sr_doc["job_id"], "resume_id": sr_doc["resume_id"]},
                {"$set": sr_doc},
                upsert=True,
            )
            await db.jobs.update_one(
                {"_id": job["_id"]}, {"$set": {"candidates_count": await db.candidates.count_documents({"job_id": str(job["_id"])})}}
            )
            out.append({
                "rank": r["rank"],
                "candidate_id": str(candidate_id),
                "resume_id": r["resume_id"],
                "name": candidate_doc["name"],
                "email": candidate_doc["email"],
                "match_score": candidate_doc["match_score"],
                "recommendation": recommendation,
                "status": candidate_doc["status"],
                "scores": screen["scores"],
                "skills": screen["skills"],
            })
        return out


def _highest_degree(education: list) -> str:
    parts = []
    for edu in education or []:
        bits = [edu.get("degree"), edu.get("university") and f"from {edu['university']}"]
        line = ", ".join(b for b in bits if b)
        if line:
            parts.append(line)
    return parts[0] if parts else ""


ranking_service = RankingService()
