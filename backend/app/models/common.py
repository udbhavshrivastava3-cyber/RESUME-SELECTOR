"""MongoDB document helpers (Motor works directly with dicts; these provide
default factories and shaping used by routes/services)."""
from datetime import datetime, timezone


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def new_user(name: str, email: str, password_hash: str, company: str, role: str = "recruiter") -> dict:
    return {
        "name": name,
        "email": email.lower(),
        "password_hash": password_hash,
        "role": role,
        "company": company,
        "created_at": utcnow(),
    }


def new_job(data: dict, created_by: str) -> dict:
    return {
        "title": data["title"],
        "department": data.get("department") or "General",
        "company": data.get("company") or "",
        "location": data.get("location") or "",
        "employment_type": data.get("employment_type") or "Full-Time",
        "experience_required": data.get("experience_required") or "Not specified",
        "education_required": data.get("education_required") or "Bachelor's degree",
        "salary_range": data.get("salary_range") or "",
        "description": data["description"],
        "required_skills": data.get("required_skills") or [],
        "preferred_skills": data.get("preferred_skills") or [],
        "status": data.get("status") or "Active",
        "candidates_count": 0,
        "created_by": created_by,
        "content_hash": None,
        "embedding": None,
        "created_at": utcnow(),
        "updated_at": utcnow(),
    }


def new_resume(filename: str, original_name: str, file_type: str, size: int,
               extracted_text: str, parsed: dict, uploaded_by: str) -> dict:
    return {
        "filename": filename,
        "original_name": original_name,
        "file_type": file_type,
        "size": size,
        "extracted_text": extracted_text,
        "parsed": parsed,
        "content_hash": None,
        "embedding": None,
        "embedding_model": None,
        "uploaded_by": uploaded_by,
        "uploaded_at": utcnow(),
    }


RESUME_PUBLIC_FIELDS = (
    "original_name", "file_type", "size", "parsed", "uploaded_at",
)
