"""Screening routes: score resume(s) against a job and rank candidates."""
from fastapi import APIRouter, Depends, HTTPException, Query

from app.config.database import get_db
from app.dependencies.auth import get_current_user
from app.services.matching_service import matching_service
from app.services.ranking_service import ranking_service
from app.utils.errors import ok

router = APIRouter(prefix="/api/screening", tags=["Screening"])


async def _load_job(db, job_id: str) -> dict:
    from bson import ObjectId
    from fastapi import HTTPException

    try:
        job = await db.jobs.find_one({"_id": ObjectId(job_id)})
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid job id format.")
    if not job:
        raise HTTPException(status_code=404, detail="Job not found.")
    return job


@router.post("/{job_id}/{resume_id}", description="Screen one resume against one job (hybrid ML scoring).")
async def screen_single(job_id: str, resume_id: str, user=Depends(get_current_user), db=Depends(get_db)):
    job = await _load_job(db, job_id)
    resume = await db.resumes.find_one({"_id": _resume_oid(resume_id)})
    if not resume:
        raise HTTPException(status_code=404, detail="Resume not found.")

    result = await matching_service.screen_resume(db, resume, job)

    # Persist/refresh screening result + candidate without ranking side effects
    from datetime import datetime, timezone

    from app.ml.ranking import RECOMMENDATION_TO_STATUS

    now = datetime.now(timezone.utc)
    candidate = await db.candidates.find_one({"resume_id": resume_id, "job_id": job_id})
    if not candidate:
        parsed = resume.get("parsed") or {}
        candidate_doc = {
            "resume_id": resume_id,
            "job_id": job_id,
            "name": parsed.get("name") or resume.get("original_name", "Unknown Candidate"),
            "email": parsed.get("email", ""),
            "phone": parsed.get("phone", ""),
            "location": parsed.get("location", ""),
            "job_title": job.get("title", ""),
            "years_of_experience": parsed.get("years_of_experience"),
            "education": "",
            "current_company": (parsed.get("companies") or [None])[0],
            "current_role": (parsed.get("job_titles") or [None])[0],
            "match_score": result["scores"]["overall"],
            "status": RECOMMENDATION_TO_STATUS.get(result["recommendation"], "Screening"),
            "created_at": now,
            "applied_date": now,
            "updated_at": now,
        }
        insert = await db.candidates.insert_one(candidate_doc)
        candidate_id = str(insert.inserted_id)
    else:
        candidate_id = str(candidate["_id"])
        await db.candidates.update_one(
            {"_id": candidate["_id"]},
            {"$set": {"match_score": result["scores"]["overall"], "updated_at": now}},
        )

    sr_doc = {
        "job_id": job_id,
        "resume_id": resume_id,
        "candidate_id": candidate_id,
        "candidate_name": candidate_doc_name(resume),
        "job_title": job.get("title", ""),
        "scores": result["scores"],
        "breakdown": result["breakdown"],
        "skills": result["skills"],
        "skill_gap_percent": result["skill_gap_percent"],
        "strengths": result["strengths"],
        "weaknesses": result["weaknesses"],
        "explainable_reasoning": result["explainable_reasoning"],
        "recommendation": result["recommendation"],
        "engine": result["engine"],
        "updated_at": now,
    }
    await db.screening_results.update_one(
        {"job_id": job_id, "resume_id": resume_id}, {"$set": sr_doc}, upsert=True
    )
    return ok({"screening": {**sr_doc, "candidate_id": candidate_id}, "candidate_id": candidate_id})


@router.post("/job/{job_id}/run", description="Batch-screen resumes for a job and produce ranked candidates.")
async def run_screening(
    job_id: str,
    resume_ids: str = Query(None, description="Comma-separated resume ids; omit to screen all resumes"),
    user=Depends(get_current_user),
    db=Depends(get_db),
):
    job = await _load_job(db, job_id)
    ids = [r.strip() for r in resume_ids.split(",") if r.strip()] if resume_ids else None
    ranked = await ranking_service.screen_all_for_job(db, job, ids)
    return ok({"job_id": job_id, "screened": len(ranked), "ranking": ranked})


@router.get("/job/{job_id}", description="Stored screening results for a job (with filters).")
async def get_results(
    job_id: str,
    min_score: int = Query(None, ge=0, le=100),
    recommendation: str = Query(None),
    page: int = Query(1, ge=1),
    limit: int = Query(50, ge=1, le=200),
    user=Depends(get_current_user),
    db=Depends(get_db),
):
    await _load_job(db, job_id)
    query = {"job_id": job_id}
    if min_score is not None:
        query["scores.overall"] = {"$gte": min_score}
    if recommendation:
        query["recommendation"] = recommendation
    total = await db.screening_results.count_documents(query)
    docs = (
        await db.screening_results.find(query)
        .sort("scores.overall", -1)
        .skip((page - 1) * limit)
        .limit(limit)
        .to_list(length=limit)
    )
    from datetime import datetime

    def clean(d):
        d = dict(d)
        d["id"] = str(d.pop("_id"))
        if isinstance(d.get("updated_at"), datetime):
            d["updated_at"] = d["updated_at"].isoformat()
        return d

    return ok({"results": [clean(d) for d in docs], "total": total, "page": page, "limit": limit})


@router.get("/job/{job_id}/ranking", description="Ranked candidates for a job (rank numbers assigned).")
async def get_ranking(job_id: str, user=Depends(get_current_user), db=Depends(get_db)):
    await _load_job(db, job_id)
    docs = await db.screening_results.find({"job_id": job_id}).sort("scores.overall", -1).to_list(1000)
    ranking, prev_score, rank = [], None, 0
    for idx, d in enumerate(docs, start=1):
        score = d.get("scores", {}).get("overall", 0)
        if prev_score is None or score != prev_score:
            rank = idx
            prev_score = score
        d["rank"] = d.get("rank") or rank
        from datetime import datetime

        if isinstance(d.get("updated_at"), datetime):
            d["updated_at"] = d["updated_at"].isoformat()
        d["id"] = str(d.pop("_id"))
        ranking.append(d)
    return ok({"job_id": job_id, "ranking": ranking})


def _resume_oid(value: str):
    from bson import ObjectId

    try:
        return ObjectId(value)
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid resume id format.")


def candidate_doc_name(resume: dict) -> str:
    return (resume.get("parsed") or {}).get("name") or resume.get("original_name", "Unknown Candidate")
