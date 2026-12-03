"""Extract raw text from PDF and DOCX resume files."""
import io
import re

from docx import Document as DocxDocument

try:
    import pymupdf as fitz  # PyMuPDF >= 1.24
except ImportError:  # pragma: no cover
    import fitz


def extract_text_from_pdf(data: bytes) -> str:
    """Extract text with PyMuPDF from an in-memory PDF."""
    parts = []
    with fitz.open(stream=data, filetype="pdf") as doc:
        for page in doc:
            parts.append(page.get_text("text"))
    text = "\n".join(parts)
    # De-hyphenate words broken across lines and collapse spacing
    text = re.sub(r"(\w)-\n(\w)", r"\1\2", text)
    return text.strip()


def extract_text_from_docx(data: bytes) -> str:
    doc = DocxDocument(io.BytesIO(data))
    parts = [p.text for p in doc.paragraphs if p.text.strip()]
    for table in doc.tables:
        for row in table.rows:
            cells = [c.text.strip() for c in row.cells if c.text.strip()]
            if cells:
                parts.append(" | ".join(cells))
    return "\n".join(parts).strip()


def extract_text(data: bytes, file_type: str) -> str:
    """Dispatch on sniffed file type: pdf | docx | doc."""
    if file_type == "pdf":
        return extract_text_from_pdf(data)
    if file_type == "docx":
        return extract_text_from_docx(data)
    if file_type == "doc":
        raise ValueError(
            "Legacy .doc files are not fully supported. Please convert to PDF or DOCX."
        )
    raise ValueError(f"Unsupported file type: {file_type}")
