"""Safe file storage helpers."""
import re
import uuid
from pathlib import Path
from typing import Tuple

from app.config.settings import settings

ALLOWED_EXTENSIONS = {".pdf", ".doc", ".docx"}
MAGIC = {
    b"%PDF": "pdf",
    b"PK\x03\x04": "docx",  # docx is a ZIP container
    b"\xd0\xcf\x11\xe0": "doc",  # legacy OLE2
}


def sniff_file_type(head: bytes) -> str:
    """Return pdf/docx/doc based on magic bytes, else empty string."""
    for magic, ftype in MAGIC.items():
        if head.startswith(magic):
            return ftype
    return ""


def make_safe_filename(original: str) -> str:
    stem = Path(original).stem
    safe = re.sub(r"[^A-Za-z0-9_-]+", "_", stem).strip("_") or "resume"
    ext = Path(original).suffix.lower()
    return f"{safe}_{uuid.uuid4().hex[:8]}{ext}"


def save_upload(content: bytes, original_name: str) -> Tuple[str, Path]:
    filename = make_safe_filename(original_name)
    settings.UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    path = settings.UPLOAD_DIR / filename
    path.write_bytes(content)
    return filename, path
