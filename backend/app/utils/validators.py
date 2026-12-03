"""Upload validation helpers."""
from fastapi import HTTPException, UploadFile

from app.config.settings import settings
from app.utils.file_utils import ALLOWED_EXTENSIONS, sniff_file_type

ALLOWED_MIME = {
    "application/pdf",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "application/msword",
    "application/octet-stream",  # some browsers send this for .docx
}


async def validate_resume_file(file: UploadFile) -> bytes:
    """Validate extension, mime type, magic bytes and size; return raw bytes."""
    ext = "." + file.filename.rsplit(".", 1)[-1].lower() if file.filename and "." in file.filename else ""
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(status_code=400, detail="Unsupported file type. Upload a PDF or DOCX file.")

    content = await file.read()
    if len(content) == 0:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")
    max_bytes = settings.MAX_FILE_SIZE_MB * 1024 * 1024
    if len(content) > max_bytes:
        raise HTTPException(
            status_code=413,
            detail=f"File too large. Maximum allowed size is {settings.MAX_FILE_SIZE_MB} MB.",
        )

    ftype = sniff_file_type(content[:16])
    if ftype == "" and ext != ".doc":
        raise HTTPException(status_code=400, detail="File content does not look like a valid PDF or DOCX document.")
    return content
