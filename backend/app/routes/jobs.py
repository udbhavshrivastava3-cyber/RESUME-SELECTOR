"""Job CRUD routes."""
from datetime import datetime, timezone

from bson import ObjectId
from fastapi import APIRouter, Depends, HTTPException, Query

from app.config.database import get_db
from app.dependencies.auth import get_current_user
from app.ml.ranking import RECOMMENDATION_TO_STATUS
from app.models import new_job, utcnow
from app.schemas.job import JobCreate, JobUpdate
from app.utils.errors import ok

router = APIRouter(prefix="/api/jobs", tags=["Jobs"])


def _serialize(job: dict) -> dict:
    job = dict(job)
    job["id"] = str(job.pop("_id"))
    for key in ("created_at", "updated_at"):
        if isinstance(job.get(key), datetime):
            job[key] = job[key].isoformat()
    job.pop("embedding", None)
    return job


async def _load_owned_job(db, job_id: str, user: dict) -> dict:
    try:
        oid = ObjectId(job_id)
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid job id format.")
    job = await db.jobs.find_one({"_id": oid})
    if not job:
        raise HTTPException(status_code=404, detail="Job not found.")
    if user.get("role") != "admin" and job.get("created_by") != str(user["_id"]):
        raise HTTPException(status_code=403, detail="You do not own this job.")
    return job


@router.post("", description="Create a job posting.")
async def create_job(payload: JobCreate, user=Depends(get_current_user), db=Depends(get_db)):
    doc = new_job(payload.model_dump(), created_by=str(user["_id"]))
    result = await db.jobs.insert_one(doc)
    doc["_id"] = result.inserted_id
    return ok({"job": _serialize(doc)})


@router.get("", description="List jobs with optional filters and pagination.")
async def list_jobs(
    search: str = Query(None, description="Text search in title/department/location"),
    status: str = Query(None),
    department: str = Query(None),
    location: str = Query(None),
    employment_type: str = Query(None),
    sort: str = Query("newest", description="newest | oldest | title"),
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    db=Depends(get_db),
    user=Depends(get_current_user),
):
    query = {}
    if status:
        query["status"] = status
    if department:
        query["department"] = department
    if location:
        query["location"] = {"$regex": location, "$options": "i"}
    if employment_type:
        query["employment_type"] = employment_type
    if search:
        query["$or"] = [
            {"title": {"$regex": search, "$options": "i"}},
            {"department": {"$regex": search, "$options": "i"}},
            {"location": {"$regex": search, "$options": "i"}},
            {"required_skills": {"$regex": f"^{search}$", "$options": "i"}},
        ]
    sort_map = {"newest": [("created_at", -1)], "oldest": [("created_at", 1)], "title": [("title", 1)]}
    cursor = db.jobs.find(query).sort(sort_map.get(sort, sort_map["newest"]))
    total = await db.jobs.count_documents(query)
    docs = await cursor.skip((page - 1) * limit).limit(limit).to_list(length=limit)
    return ok({"jobs": [_serialize(j) for j in docs], "total": total, "page": page, "limit": limit})


@router.get("/{job_id}", description="Get a single job by id.")
async def get_job(job_id: str, db=Depends(get_db), user=Depends(get_current_user)):
    job = await _load_owned_job(db, job_id, user) if user.get("role") != "admin" else await db.jobs.find_one({"_id": _try_oid(job_id)})
    if not job:
        raise HTTPException(status_code=404, detail="Job not found.")
    return ok({"job": _serialize(job)})


@router.put("/{job_id}", description="Update a job (re-embeds on next screening if content changed).")
async def update_job(job_id: str, payload: JobUpdate, user=Depends(get_current_user), db=Depends(get_db)):
    job = await _load_owned_job(db, job_id, user)
    updates = {k: v for k, v in payload.model_dump().items() if v is not None}
    updates["updated_at"] = utcnow()
    # Invalidate cached embedding when content changed
    content_keys = {"title", "description", "required_skills", "preferred_skills",
                    "experience_required", "education_required"}
    if content_keys & updates.keys():
        await db.jobs.update_one({"_id": job["_id"]}, {"$set": {"content_hash": None, "embedding": None}})
    await db.jobs.update_one({"_id": job["_id"]}, {"$set": updates})
    refreshed = await db.jobs.find_one({"_id": job["_id"]})
    return ok({"job": _serialize(refreshed)})


@router.delete("/{job_id}", description="Delete a job (owner or admin).")
async def delete_job(job_id: str, user=Depends(get_current_user), db=Depends(get_db)):
    job = await _load_owned_job(db, job_id, user)
    await db.jobs.delete_one({"_id": job["_id"]})
    await db.screening_results.delete_many({"job_id": job_id})
    return ok({"message": "Job deleted."})


def _try_oid(value: str):
    try:
        return ObjectId(value)
    except Exception:
        return None
