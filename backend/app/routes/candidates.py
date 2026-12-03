"""Candidate pipeline routes."""
from datetime import datetime

from bson import ObjectId
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel

from app.config.database import get_db
from app.dependencies.auth import get_current_user
from app.utils.errors import ok

router = APIRouter(prefix="/api/candidates", tags=["Candidates"])

VALID_STATUSES = {"Screening", "Shortlisted", "Interview Recommended", "Interviewed", "Rejected"}


class StatusUpdate(BaseModel):
    status: str


def _serialize(doc: dict) -> dict:
    doc = dict(doc)
    doc["id"] = str(doc.pop("_id"))
    for key in ("created_at", "updated_at", "applied_date"):
        if isinstance(doc.get(key), datetime):
            doc[key] = doc[key].isoformat()
    return doc


@router.get("", description="List candidates with filters and pagination.")
async def list_candidates(
    search: str = Query(None, description="Search name/email"),
    job_id: str = Query(None),
    status: str = Query(None),
    min_score: int = Query(None, ge=0, le=100),
    sort: str = Query("score", description="score | name | newest"),
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    user=Depends(get_current_user),
    db=Depends(get_db),
):
    query = {}
    if job_id:
        query["job_id"] = job_id
    if status:
        query["status"] = status
    if min_score is not None:
        query["match_score"] = {"$gte": min_score}
    if search:
        query["$or"] = [
            {"name": {"$regex": search, "$options": "i"}},
            {"email": {"$regex": search, "$options": "i"}},
        ]
    sort_map = {"score": [("match_score", -1)], "name": [("name", 1)], "newest": [("created_at", -1)]}
    total = await db.candidates.count_documents(query)
    docs = (
        await db.candidates.find(query)
        .sort(sort_map.get(sort, sort_map["score"]))
        .skip((page - 1) * limit)
        .limit(limit)
        .to_list(length=limit)
    )
    # Attach interview verdicts where present
    rec_map = {}
    async for rec in db.interview_recommendations.find({}, {"candidate_id": 1, "verdict": 1, "score": 1}):
        rec_map[rec["candidate_id"]] = {
            "verdict": rec.get("verdict"),
            "score": rec.get("score"),
        }
    out = []
    for d in docs:
        s = _serialize(d)
        rid = s["id"]
        s["interview_recommendation"] = rec_map.get(rid)
        out.append(s)
    return ok({"candidates": out, "total": total, "page": page, "limit": limit})


@router.get("/{candidate_id}", description="Candidate detail incl. screening + interview data.")
async def get_candidate(candidate_id: str, user=Depends(get_current_user), db=Depends(get_db)):
    doc = await db.candidates.find_one({"_id": _oid(candidate_id)})
    if not doc:
        raise HTTPException(status_code=404, detail="Candidate not found.")
    screening = await db.screening_results.find_one({"candidate_id": candidate_id})
    interview = await db.interview_recommendations.find_one({"candidate_id": candidate_id})
    resume = None
    if doc.get("resume_id"):
        raw = await db.resumes.find_one(
            {"_id": _oid(doc["resume_id"])}, {"parsed": 1, "original_name": 1}
        )
        if raw:
            resume = {"id": str(raw["_id"]), "original_name": raw.get("original_name"), "parsed": raw.get("parsed")}
    screening = _clean(screening)
    interview = _clean(interview)
    return ok({
        "candidate": _serialize(doc),
        "screening": screening,
        "interview_recommendation": interview,
        "resume": resume,
    })


@router.put("/{candidate_id}/status", description="Update pipeline status (recruiter decision).")
async def update_status(candidate_id: str, payload: StatusUpdate, user=Depends(get_current_user), db=Depends(get_db)):
    if payload.status not in VALID_STATUSES:
        raise HTTPException(status_code=422, detail=f"status must be one of {sorted(VALID_STATUSES)}")
    result = await db.candidates.update_one(
        {"_id": _oid(candidate_id)}, {"$set": {"status": payload.status, "updated_at": datetime.now(timezone.utc)}}
    )
    if not result.matched_count:
        raise HTTPException(status_code=404, detail="Candidate not found.")
    return ok({"message": "Status updated.", "status": payload.status})


@router.delete("/{candidate_id}", description="Remove a candidate from the pipeline.")
async def delete_candidate(candidate_id: str, user=Depends(get_current_user), db=Depends(get_db)):
    result = await db.candidates.delete_one({"_id": _oid(candidate_id)})
    if not result.deleted_count:
        raise HTTPException(status_code=404, detail="Candidate not found.")
    await db.screening_results.delete_many({"candidate_id": candidate_id})
    await db.interview_recommendations.delete_many({"candidate_id": candidate_id})
    return ok({"message": "Candidate removed."})


def _oid(value: str):
    try:
        return ObjectId(value)
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid id format.")


def _clean(doc):
    if not doc:
        return None
    doc = dict(doc)
    doc["id"] = str(doc.pop("_id"))
    for key in ("created_at", "updated_at"):
        if isinstance(doc.get(key), datetime):
            doc[key] = doc[key].isoformat()
    return doc


from datetime import timezone  # noqa: E402
