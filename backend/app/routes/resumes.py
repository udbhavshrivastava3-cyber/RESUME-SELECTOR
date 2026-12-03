"""Resume upload/parsing/CRUD routes."""
from datetime import datetime

from bson import ObjectId
from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile

from app.config.database import get_db
from app.dependencies.auth import get_current_user
from app.models import RESUME_PUBLIC_FIELDS, new_resume
from app.services.ai_service import ai_service
from app.services.embedding_service import embedding_service
from app.services.resume_extractor import ResumeExtractor
from app.services.resume_parser import extract_text
from app.services.skill_extractor import load_taxonomy
from app.utils.errors import ok
from app.utils.file_utils import save_upload
from app.utils.validators import validate_resume_file

router = APIRouter(prefix="/api/resumes", tags=["Resumes"])
extractor = ResumeExtractor()


def _serialize(doc: dict, include_text: bool = False) -> dict:
    doc = dict(doc)
    doc["id"] = str(doc.pop("_id"))
    for key in ("uploaded_at",):
        if isinstance(doc.get(key), datetime):
            doc[key] = doc[key].isoformat()
    if not include_text:
        doc.pop("extracted_text", None)
    doc.pop("embedding", None)
    return doc


@router.post("/upload", description="Upload a PDF/DOCX resume; parse + store structured data.")
async def upload_resume(
    file: UploadFile = File(...),
    job_id: str = Form(None),
    use_ai_extract: bool = Form(False),
    user=Depends(get_current_user),
    db=Depends(get_db),
):
    content = await validate_resume_file(file)
    file_type = sniffed_type(content, file.filename)
    text = await run_in_thread(extract_text, content, file_type)
    if not text or len(text.strip()) < 30:
        raise HTTPException(status_code=422, detail="Could not extract readable text from this file. Is it a scanned/image-only PDF?")

    parsed = extractor.extract(text)

    # LLM-assisted enrichment is always-on (retries + model failover inside
    # ai_service; silently degrades if the provider is unreachable).
    # Deterministic extraction stays the source of truth for missing fields.
    if ai_service.enabled:
        llm = ai_service.extract_resume_information(text)
        if llm:
            for key in ("name", "email", "phone", "location", "summary"):
                if not parsed.get(key) and llm.get(key):
                    parsed[key] = llm[key]
            for key in ("skills", "certifications", "achievements"):
                merged = list(dict.fromkeys((parsed.get(key) or []) + (llm.get(key) or [])))
                parsed[key] = merged

    doc = new_resume(
        filename=saved_name(content, file.filename),
        original_name=file.filename or "resume",
        file_type=file_type,
        size=len(content),
        extracted_text=text,
        parsed=parsed,
        uploaded_by=str(user["_id"]),
    )
    result = await db.resumes.insert_one(doc)
    doc["_id"] = result.inserted_id

    return ok({
        "resume_id": str(result.inserted_id),
        "file_name": doc["original_name"],
        "resume": parsed,
    })


@router.get("", description="List uploaded resumes (no raw text).")
async def list_resumes(
    search: str = Query(None, description="Search name/email/filename"),
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    user=Depends(get_current_user),
    db=Depends(get_db),
):
    query = {}
    if search:
        query["$or"] = [
            {"parsed.name": {"$regex": search, "$options": "i"}},
            {"parsed.email": {"$regex": search, "$options": "i"}},
            {"original_name": {"$regex": search, "$options": "i"}},
        ]
    total = await db.resumes.count_documents(query)
    docs = (
        await db.resumes.find(query)
        .sort("uploaded_at", -1)
        .skip((page - 1) * limit)
        .limit(limit)
        .to_list(length=limit)
    )
    return ok({"resumes": [_serialize(d) for d in docs], "total": total, "page": page, "limit": limit})


@router.get("/skills/taxonomy", description="Full skill taxonomy (extendable via app/data/skills_taxonomy.json).")
async def get_taxonomy():
    return ok(load_taxonomy()["list"])


@router.get("/{resume_id}", description="Get parsed resume data by id.")
async def get_resume(resume_id: str, include_text: bool = Query(False), user=Depends(get_current_user), db=Depends(get_db)):
    doc = await db.resumes.find_one({"_id": _oid(resume_id)})
    if not doc:
        raise HTTPException(status_code=404, detail="Resume not found.")
    return ok({"resume": _serialize(doc, include_text)})


@router.delete("/{resume_id}", description="Delete a resume and its screening artifacts.")
async def delete_resume(resume_id: str, user=Depends(get_current_user), db=Depends(get_db)):
    doc = await db.resumes.find_one({"_id": _oid(resume_id)})
    if not doc:
        raise HTTPException(status_code=404, detail="Resume not found.")
    await db.resumes.delete_one({"_id": doc["_id"]})
    await db.screening_results.delete_many({"resume_id": resume_id})
    await db.candidates.delete_many({"resume_id": resume_id})
    return ok({"message": "Resume deleted."})


def _oid(value: str):
    try:
        return ObjectId(value)
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid id format.")


def sniffed_type(content: bytes, filename: str) -> str:
    from app.utils.file_utils import sniff_file_type

    ftype = sniff_file_type(content[:16])
    if ftype:
        return ftype
    ext = (filename or "").lower().rsplit(".", 1)[-1]
    return {"doc": "doc"}.get(ext, "doc")


def saved_name(content: bytes, filename: str) -> str:
    from app.utils.file_utils import make_safe_filename

    return make_safe_filename(filename or "resume")


async def run_in_thread(func, *args):
    import asyncio

    return await asyncio.to_thread(func, *args)
