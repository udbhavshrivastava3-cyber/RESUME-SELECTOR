"""Interview recommendation routes."""
from datetime import datetime

from bson import ObjectId
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from app.config.database import get_db
from app.dependencies.auth import get_current_user
from app.services.interview_service import InterviewService
from app.utils.errors import ok

router = APIRouter(prefix="/api/interviews", tags=["Interviews"])


class GenerateRequest(BaseModel):
    candidate_id: str


def _clean(doc):
    if not doc:
        return None
    doc = dict(doc)
    if "_id" in doc:
        doc["id"] = str(doc.pop("_id"))
    for key in ("created_at", "updated_at"):
        if isinstance(doc.get(key), datetime):
            doc[key] = doc[key].isoformat()
    return doc


@router.post("/generate", description="Generate personalized interview questions for a candidate (resume-grounded).")
async def generate(payload: GenerateRequest, user=Depends(get_current_user), db=Depends(get_db)):
    candidate = await db.candidates.find_one({"_id": _oid(payload.candidate_id)})
    if not candidate:
        raise HTTPException(status_code=404, detail="Candidate not found.")
    service = InterviewService()
    rec = await service.generate_for_candidate(db, candidate)
    return ok({"interview_recommendation": _clean(rec)})


@router.get("/candidate/{candidate_id}", description="Get stored interview recommendation for a candidate.")
async def by_candidate(candidate_id: str, user=Depends(get_current_user), db=Depends(get_db)):
    rec = await db.interview_recommendations.find_one({"candidate_id": candidate_id})
    if not rec:
        raise HTTPException(status_code=404, detail="No interview recommendation for this candidate yet. POST /api/interviews/generate first.")
    return ok({"interview_recommendation": _clean(rec)})


@router.get("/{rec_id}", description="Get interview recommendation by id.")
async def by_id(rec_id: str, user=Depends(get_current_user), db=Depends(get_db)):
    rec = await db.interview_recommendations.find_one({"_id": _oid(rec_id)})
    if not rec:
        raise HTTPException(status_code=404, detail="Interview recommendation not found.")
    return ok({"interview_recommendation": _clean(rec)})


def _oid(value: str):
    try:
        return ObjectId(value)
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid id format.")
