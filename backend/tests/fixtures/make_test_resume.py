"""Generate realistic test resumes (PDF + DOCX) for smoke tests."""
import sys
from pathlib import Path

RESUME_TEXT = """Aarav Sharma
San Jose, CA | aarav.sharma@example.com | +1 (415) 890-2341 | github.com/aaravsharma

PROFESSIONAL SUMMARY
Senior Software Engineer with 5 years of experience building high-throughput
Python backends and reactive web frontends.

TECHNICAL SKILLS
Languages: Python, TypeScript, SQL
Frameworks: FastAPI, React, PyTest
Databases: MongoDB, PostgreSQL, Redis
Cloud & DevOps: Docker, AWS, Git, CI/CD
Machine Learning: scikit-learn, pandas, NumPy

WORK EXPERIENCE
Senior Software Engineer | Nexus Innovations, San Jose, CA | Mar 2021 - Present
- Architected an automated document parsing pipeline processing 50K documents/day
  using FastAPI, MongoDB and Redis caching.
- Reduced p95 API latency by 42% by introducing async I/O and connection pooling.
Software Engineer | TechNest Labs, Bengaluru, India | Jul 2019 - Feb 2021
- Built React + TypeScript dashboards consumed by 30K monthly active users.
- Wrote pytest test suites raising coverage from 54% to 88%.

EDUCATION
M.S. Computer Science, Stanford University, 2021
B.Tech Information Technology, VIT Vellore, 2019

PROJECTS
ResumeIQ Clone - personal project
- Implemented semantic resume matching with sentence-transformers and FastAPI.

CERTIFICATIONS
AWS Certified Solutions Architect - Associate (2022)
MongoDB Certified Developer (2021)

ACHIEVEMENTS
Winner, Nexus Innovations internal hackathon 2022.
"""


def make_pdf(path: str) -> None:
    import fitz

    doc = fitz.open()
    page = doc.new_page()
    y = 50
    for line in RESUME_TEXT.splitlines():
        page.insert_text((50, y), line, fontsize=9, fontname="helv")
        y += 13
    doc.save(path)
    doc.close()


def make_docx(path: str) -> None:
    import docx

    d = docx.Document()
    for line in RESUME_TEXT.splitlines():
        d.add_paragraph(line)
    d.save(path)


if __name__ == "__main__":
    out = Path(sys.argv[1] if len(sys.argv) > 1 else ".")
    out.mkdir(parents=True, exist_ok=True)
    make_pdf(str(out / "aarav_sharma_resume.pdf"))
    make_docx(str(out / "aarav_sharma_resume.docx"))
    print(f"wrote {out/'aarav_sharma_resume.pdf'} and {out/'aarav_sharma_resume.docx'}")
