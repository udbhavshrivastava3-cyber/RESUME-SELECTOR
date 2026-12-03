"""Interview recommendation engine.

Deterministic, resume-grounded question generation, always enriched by the
LLM layer (which retries with backoff and fails over across models).
Questions reference ONLY actual resume facts (projects, employers, skills).
If the provider is genuinely unreachable, the deterministic result stands
and the failure is logged.
"""
import logging
import uuid
from datetime import datetime, timezone

from app.config.settings import settings
from app.services import ai_service

logger = logging.getLogger("resumeiq.interviews")

DIFFICULTY_BY_SKILL = {
    "default": ("Hard", "Medium", "Easy"),
}


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _q(questions: list, category: str, difficulty: str, question: str, rubric: str) -> None:
    questions.append({
        "id": f"q-{uuid.uuid4().hex[:8]}",
        "category": category,
        "difficulty": difficulty,
        "question": question,
        "rubric": rubric,
    })


class InterviewService:
    async def generate_for_candidate(self, db, candidate: dict) -> dict:
        """Create (or regenerate) the interview recommendation for a candidate."""
        resume = await db.resumes.find_one({"_id": _oid(candidate["resume_id"])})
        job = await db.jobs.find_one({"_id": _oid(candidate["job_id"])}) if candidate.get("job_id") else None
        screening = await db.screening_results.find_one(
            {"candidate_id": str(candidate["_id"])}
        )

        parsed = (resume or {}).get("parsed") or {}
        skills = parsed.get("skills", [])
        projects = parsed.get("projects", [])
        experience = parsed.get("experience", [])
        missing = (screening or {}).get("skills", {}).get("missing", []) or []
        matched = (screening or {}).get("skills", {}).get("matched", []) or skills[:5]
        overall = (screening or {}).get("scores", {}).get("overall") or candidate.get("match_score") or 0

        questions = []

        # ---- Technical: from actual matched skills ----
        tech_primary = [s for s in matched if _is_techy(s)][:4]
        if not tech_primary:
            tech_primary = skills[:3]
        for skill in tech_primary[:3]:
            diff = "Hard" if overall >= 85 else "Medium" if overall >= 70 else "Easy"
            _q(
                questions, "Technical", diff,
                f"Explain how you have used {skill} in your recent work, including a specific challenge you solved with it.",
                f"Expect concrete {skill} usage: design decisions, trade-offs, and outcomes. Strong answers reference real systems and measurable results.",
            )

        # ---- Coding: based on primary programming language ----
        langs = parsed.get("programming_languages") or ["Python"]
        lang = langs[0]
        _q(
            questions, "Coding", "Medium",
            f"Write a function in {lang} that processes a list of records and returns an aggregated summary. Walk through your approach before coding.",
            f"Look for clean {lang} idioms, input validation, complexity analysis, and tests or edge-case discussion.",
        )

        # ---- Project: only from actual parsed projects ----
        if projects:
            project = projects[0]
            pname = project.get("name") or "your project"
            company_ctx = f" at {experience[0].get('company')}" if experience and experience[0].get("company") else ""
            _q(
                questions, "Project", "Medium",
                f"Walk us through the '{pname}' project{company_ctx}: what problem did it solve, and what was your specific contribution?",
                "Evaluate end-to-end ownership: requirements, architecture, implementation details, and measurable outcomes.",
            )
            if len(projects) > 1:
                p2 = projects[1].get("name") or "your second project"
                _q(
                    questions, "Project", "Hard",
                    f"In '{p2}', what was the hardest technical decision you made, and what alternatives did you consider?",
                    "Strong answers compare trade-offs (performance, cost, maintainability) and justify the final choice with evidence.",
                )

        # ---- Skill gap: probe missing required skills ----
        for skill in missing[:2]:
            _q(
                questions, "Skill Gap", "Medium",
                f"The role requires {skill}, and your resume does not mention it. How would you ramp up on {skill} quickly, and what transferable experience helps you?",
                "Assess learning agility and honest self-assessment; look for transferable fundamentals rather than bluffing.",
            )

        # ---- Behavioral: leadership/teamwork signals from resume ----
        current_company = (parsed.get("companies") or ["your current team"])[0]
        _q(
            questions, "Behavioral", "Easy",
            f"Tell us about a time at {current_company} (or a previous role) when you disagreed with a teammate about a technical approach. How was it resolved?",
            "STAR format; check empathy, data-driven argumentation, and outcome ownership.",
        )

        # ---- Situational: job-specific scaling scenario ----
        job_title = (job or {}).get("title", "this role")
        top_required = ((job or {}).get("required_skills") or ["the core stack"])[:2]
        _q(
            questions, "Situational", "Hard",
            f"Imagine you join as {job_title} and the system built on {', '.join(top_required)} suddenly degrades under 10x traffic. Walk us through your triage steps.",
            "Expect: metric baselining, bottleneck isolation, graceful degradation, communication, and post-incident review.",
        )

        # ---- HR ----
        _q(
            questions, "HR", "Easy",
            "What motivates you about this role, and what are your expectations for the first 90 days?",
            "Assess role alignment, realistic planning, and communication clarity.",
        )

        summary, focus, generated_by = self._summarize(
            candidate, overall, matched, missing, parsed, questions
        )

        # LLM enhancement is always-on (provider-side retries + model
        # failover inside ai_service). If it still fails, the deterministic
        # result stands and the failure is logged, not silently dropped.
        if ai_service.ai_service.enabled:
            try:
                llm = ai_service.ai_service.generate_interview_questions(
                    candidate={
                        "name": candidate.get("name"),
                        "skills": skills,
                        "matched_skills": matched,
                        "missing_skills": missing,
                        "projects": projects,
                        "experience": experience,
                        "education": parsed.get("education", []),
                        "years_of_experience": parsed.get("years_of_experience"),
                        "match_score": overall,
                    },
                    job={
                        "title": (job or {}).get("title"),
                        "description": (job or {}).get("description"),
                        "required_skills": (job or {}).get("required_skills", []),
                        "preferred_skills": (job or {}).get("preferred_skills", []),
                    },
                )
                if llm and llm.get("questions"):
                    summary = llm.get("summary", summary)
                    focus = llm.get("suggested_focus", focus)
                    generated_by = f"llm ({settings.AI_MODEL})"
                    for q in llm["questions"][:10]:
                        if not isinstance(q, dict) or not q.get("question"):
                            continue
                        questions.append({
                            "id": f"q-{uuid.uuid4().hex[:8]}",
                            "category": _clean_cat(q.get("category", "Technical")),
                            "difficulty": _clean_diff(q.get("difficulty", "Medium")),
                            "question": str(q["question"])[:500],
                            "rubric": str(q.get("rubric", ""))[:500],
                        })
            except Exception as exc:
                # Deterministic engine result stands — but never silently.
                logger.warning("LLM interview enrichment failed (%s: %s); using deterministic questions", type(exc).__name__, exc)

        rec = {
            "candidate_id": str(candidate["_id"]),
            "job_id": candidate.get("job_id"),
            "verdict": self._verdict(overall),
            "score": round(float(overall)),
            "summary": summary,
            "suggested_focus": focus,
            "questions": questions,
            "generated_by": generated_by,
            "updated_at": _now(),
        }
        await db.interview_recommendations.update_one(
            {"candidate_id": rec["candidate_id"]},
            {"$set": rec, "$setOnInsert": {"created_at": _now()}},
            upsert=True,
        )
        # Return the stored document so the response includes _id/created_at.
        stored = await db.interview_recommendations.find_one(
            {"candidate_id": rec["candidate_id"]}
        )
        return stored if stored else rec

    def _summarize(self, candidate, overall, matched, missing, parsed, questions) -> tuple:
        name = candidate.get("name") or "The candidate"
        years = parsed.get("years_of_experience")
        if overall >= settings.THRESHOLD_STRONGLY_RECOMMEND:
            verdict_line = "Exceptional alignment with the role"
        elif overall >= settings.THRESHOLD_RECOMMEND:
            verdict_line = "Solid alignment with the role"
        elif overall >= settings.THRESHOLD_REVIEW:
            verdict_line = "Partial alignment; worth a screening conversation"
        else:
            verdict_line = "Limited alignment with core requirements"
        years_line = f" with {years} years of experience" if years else ""
        matched_line = f"Matched skills include {', '.join(matched[:4])}" if matched else "Few required skills matched"
        missing_line = f"Key gaps: {', '.join(missing[:3])}" if missing else "No significant skill gaps detected"
        summary = (
            f"{verdict_line} (match score {overall}). {name}{years_line}. "
            f"{matched_line}. {missing_line}."
        )
        focus_parts = []
        if missing:
            focus_parts.append(f"Probe depth on gap skills ({', '.join(missing[:3])})")
        if parsed.get("projects"):
            focus_parts.append(f"Verify ownership of '{parsed['projects'][0].get('name', 'key projects')}'")
        if not focus_parts:
            focus_parts.append("Validate technical depth on matched skills")
        focus = "; ".join(focus_parts) + "."
        return summary, focus, "deterministic-nlp"

    @staticmethod
    def _verdict(overall: float) -> str:
        if overall >= settings.THRESHOLD_STRONGLY_RECOMMEND:
            return "Strongly Recommended"
        if overall >= settings.THRESHOLD_RECOMMEND:
            return "Recommended for Interview"
        if overall >= settings.THRESHOLD_REVIEW:
            return "Review"
        return "Not Recommended"


def _clean_cat(value: str) -> str:
    allowed = {"Technical", "Coding", "Project", "Skill Gap", "Behavioral", "Situational", "HR"}
    value = str(value).strip().title()
    for a in allowed:
        if value.lower() in a.lower() or a.lower() in value.lower():
            return a
    return "Technical"


def _clean_diff(value: str) -> str:
    value = str(value).strip().capitalize()
    return value if value in {"Easy", "Medium", "Hard"} else "Medium"


def _is_techy(skill: str) -> bool:
    from app.services.skill_extractor import load_taxonomy

    taxonomy = load_taxonomy()
    entry = taxonomy["by_name"].get(skill.lower())
    if not entry:
        return True
    return entry.get("category") in {"programming", "framework", "database", "aiml", "devops", "cloud", "data"}


def _oid(value: str):
    from bson import ObjectId

    try:
        return ObjectId(value)
    except Exception:
        return None
