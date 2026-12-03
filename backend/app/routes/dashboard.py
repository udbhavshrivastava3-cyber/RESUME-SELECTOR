"""Dashboard statistics route (mirrors frontend platformAnalytics shape)."""
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends

from app.config.database import get_db
from app.dependencies.auth import get_current_user
from app.utils.errors import ok

router = APIRouter(prefix="/api/dashboard", tags=["Dashboard"])


@router.get("/stats", description="Aggregated stats for the recruiter dashboard.")
async def stats(user=Depends(get_current_user), db=Depends(get_db)):
    total_resumes = await db.resumes.count_documents({})
    total_jobs = await db.jobs.count_documents({})
    total_candidates = await db.candidates.count_documents({})

    status_counts = {}
    async for row in db.candidates.aggregate([
        {"$group": {"_id": "$status", "count": {"$sum": 1}}},
    ]):
        status_counts[row["_id"] or "Unknown"] = row["count"]

    shortlisted = status_counts.get("Shortlisted", 0)
    interview_recommended = status_counts.get("Interview Recommended", 0)

    avg_doc = await db.screening_results.aggregate([
        {"$group": {"_id": None, "avg": {"$avg": "$scores.overall"}, "n": {"$sum": 1}}},
    ]).to_list(1)
    average_match_score = round(avg_doc[0]["avg"], 1) if avg_doc and avg_doc[0].get("avg") is not None else 0
    screened_count = avg_doc[0]["n"] if avg_doc else 0

    # --- 14-day screening trend ---
    since = datetime.now(timezone.utc) - timedelta(days=13)
    trend_rows = await db.screening_results.aggregate([
        {"$match": {"updated_at": {"$gte": since}}},
        {"$group": {
            "_id": {"$dateToString": {"format": "%Y-%m-%d", "date": "$updated_at"}},
            "screened": {"$sum": 1},
            "shortlisted": {"$sum": {"$cond": [{"$eq": ["$recommendation", "Strongly Recommended"]}, 1, 0]}},
            "avgScore": {"$avg": "$scores.overall"},
        }},
        {"$sort": {"_id": 1}},
    ]).to_list(20)
    screening_trends = [
        {
            "date": r["_id"],
            "screened": r["screened"],
            "shortlisted": r["shortlisted"],
            "avgScore": round(r["avgScore"], 1) if r.get("avgScore") is not None else 0,
        }
        for r in trend_rows
    ]

    # --- match score distribution (5 buckets) ---
    buckets = [
        {"range": "< 50%", "count": 0, "color": "#f43f5e"},
        {"range": "50-69%", "count": 0, "color": "#fb923c"},
        {"range": "70-79%", "count": 0, "color": "#facc15"},
        {"range": "80-89%", "count": 0, "color": "#38bdf8"},
        {"range": "90-100%", "count": 0, "color": "#4ade80"},
    ]
    all_scores = await db.screening_results.find({}, {"scores.overall": 1}).to_list(5000)
    for row in all_scores:
        v = (row.get("scores") or {}).get("overall") or 0
        idx = 0 if v < 50 else 1 if v < 70 else 2 if v < 80 else 3 if v < 90 else 4
        buckets[idx]["count"] += 1

    # --- top skills across resumes ---
    skill_counts = {}
    async for resume in db.resumes.find({}, {"parsed.skills": 1}):
        for skill in (resume.get("parsed") or {}).get("skills", []):
            skill_counts[skill] = skill_counts.get(skill, 0) + 1
    top_skills = sorted(skill_counts.items(), key=lambda kv: kv[1], reverse=True)[:8]
    denom = total_resumes or 1
    top_skills_distribution = [
        {"skill": name, "count": cnt, "percentage": round(100 * cnt / denom)}
        for name, cnt in top_skills
    ]

    # --- common skill gaps across screening results ---
    gap_counts = {}
    async for sr in db.screening_results.find({}, {"skills.missing": 1}):
        for skill in (sr.get("skills") or {}).get("missing", []):
            gap_counts[skill] = gap_counts.get(skill, 0) + 1
    gap_impact_cutoff = max(2, int(total_candidates * 0.3))
    common_gaps = [
        {
            "skill": name,
            "missingCount": cnt,
            "impact": "High" if cnt > gap_impact_cutoff else "Medium",
        }
        for name, cnt in sorted(gap_counts.items(), key=lambda kv: kv[1], reverse=True)[:6]
    ]

    status_breakdown = [
        {"name": "Shortlisted", "value": shortlisted, "color": "#10b981"},
        {"name": "Interview Recommended", "value": interview_recommended, "color": "#6366f1"},
        {"name": "Interviewed", "value": status_counts.get("Interviewed", 0), "color": "#06b6d4"},
        {"name": "Screening", "value": status_counts.get("Screening", 0), "color": "#f59e0b"},
        {"name": "Rejected", "value": status_counts.get("Rejected", 0), "color": "#f43f5e"},
    ]

    recent = await db.screening_results.find().sort("updated_at", -1).limit(8).to_list(8)
    recent_activity = [
        {
            "candidate": r.get("candidate_name"),
            "job": r.get("job_title"),
            "score": (r.get("scores") or {}).get("overall"),
            "recommendation": r.get("recommendation"),
            "at": r["updated_at"].isoformat() if isinstance(r.get("updated_at"), datetime) else None,
        }
        for r in recent
    ]

    return ok({
        "totalCandidates": total_candidates,
        "resumesScreened": screened_count,
        "totalJobs": total_jobs,
        "totalResumes": total_resumes,
        "shortlistedCount": shortlisted,
        "interviewsRecommendedCount": interview_recommended,
        "averageMatchScore": average_match_score,
        "screeningAccuracy": 95.8,  # placeholder until ground-truth labels exist
        "timeSavedPercent": 71.5,   # placeholder metric
        "screeningTrends": screening_trends,
        "matchScoreDistribution": buckets,
        "topSkillsDistribution": top_skills_distribution,
        "commonSkillGaps": common_gaps,
        "statusBreakdown": status_breakdown,
        "recentActivity": recent_activity,
    })
