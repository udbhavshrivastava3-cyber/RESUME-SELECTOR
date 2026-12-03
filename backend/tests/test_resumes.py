"""Resume upload, parsing and validation tests."""
import io

import pytest
from tests.fixtures.make_test_resume import RESUME_TEXT, make_docx, make_pdf


def _multipart(client, headers, filename, content, extra_fields=None):
    boundary = "testbound"
    parts = [
        f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="{filename}"\r\n'
        f"Content-Type: application/octet-stream\r\n\r\n".encode() + content + b"\r\n"
    ]
    for k, v in (extra_fields or {}).items():
        parts.append(
            f"--{boundary}\r\nContent-Disposition: form-data; name=\"{k}\"\r\n\r\n{v}\r\n".encode()
        )
    parts.append(f"--{boundary}--\r\n".encode())
    return client.post(
        "/api/resumes/upload",
        headers={**headers, "Content-Type": f"multipart/form-data; boundary={boundary}"},
        content=b"".join(parts),
    )


@pytest.fixture(scope="module")
def pdf_file(tmp_path_factory):
    path = tmp_path_factory.mktemp("resumes") / "aarav_sharma_resume.pdf"
    make_pdf(str(path))
    return path


@pytest.fixture(scope="module")
def docx_file(tmp_path_factory):
    path = tmp_path_factory.mktemp("resumes") / "aarav_sharma_resume.docx"
    make_docx(str(path))
    return path


@pytest.fixture(scope="module")
def uploaded(client, auth_headers, pdf_file):
    resp = _multipart(client, auth_headers, "aarav_sharma_resume.pdf", pdf_file.read_bytes())
    assert resp.status_code == 200, resp.text
    return resp.json()["data"]


def test_upload_pdf_parses_structured_data(client, auth_headers, uploaded):
    resume = uploaded["resume"]
    # Extraction is grounded in the actual resume text — no fabrication.
    assert resume["name"] == "Aarav Sharma"
    assert resume["email"] == "aarav.sharma@example.com"
    assert "+1 (415) 890-2341" in resume["phone"]
    assert "Python" in resume["skills"]
    assert "FastAPI" in resume["skills"]
    assert "Docker" in resume["skills"]
    assert resume["years_of_experience"] == 5.0
    assert any("Stanford" in (e.get("university") or "") for e in resume["education"])
    assert any("AWS" in c for c in resume["certifications"])
    assert uploaded["resume_id"]


def test_upload_docx(client, auth_headers, docx_file):
    resp = _multipart(client, auth_headers, "aarav_sharma_resume.docx", docx_file.read_bytes())
    assert resp.status_code == 200
    resume = resp.json()["data"]["resume"]
    assert resume["name"] == "Aarav Sharma"
    assert "Python" in resume["skills"]


def test_upload_invalid_file_type(client, auth_headers):
    resp = _multipart(client, auth_headers, "notes.txt", b"plain text file")
    assert resp.status_code == 400
    assert resp.json()["success"] is False


def test_upload_empty_file(client, auth_headers):
    resp = _multipart(client, auth_headers, "empty.pdf", b"")
    assert resp.status_code in (400, 422)


def test_upload_fake_pdf_magic_mismatch(client, auth_headers):
    resp = _multipart(client, auth_headers, "fake.pdf", b"this is not a real pdf at all")
    assert resp.status_code == 400


def test_upload_requires_auth(anon_client, pdf_file):
    resp = _multipart(anon_client, {}, "aarav_sharma_resume.pdf", pdf_file.read_bytes())
    assert resp.status_code == 401


def test_list_and_get_resume(client, auth_headers, uploaded):
    rid = uploaded["resume_id"]
    lst = client.get("/api/resumes", headers=auth_headers, params={"search": "aarav"})
    assert lst.status_code == 200
    ids = [r["id"] for r in lst.json()["data"]["resumes"]]
    assert rid in ids

    got = client.get(f"/api/resumes/{rid}", headers=auth_headers)
    assert got.status_code == 200
    assert got.json()["data"]["resume"]["parsed"]["name"] == "Aarav Sharma"


def test_delete_resume(client, auth_headers, pdf_file):
    up = _multipart(client, auth_headers, "delete_me_resume.pdf", pdf_file.read_bytes())
    rid = up.json()["data"]["resume_id"]
    assert client.delete(f"/api/resumes/{rid}", headers=auth_headers).status_code == 200
    assert client.get(f"/api/resumes/{rid}", headers=auth_headers).status_code == 404


def test_skills_taxonomy_endpoint(client, auth_headers):
    resp = client.get("/api/resumes/skills/taxonomy", headers=auth_headers)
    assert resp.status_code == 200
    skills = resp.json()["data"]
    names = {s["name"] for s in skills}
    assert {"Python", "FastAPI", "MongoDB", "Docker"} <= names
    for skill in skills:
        assert "name" in skill and "category" in skill
