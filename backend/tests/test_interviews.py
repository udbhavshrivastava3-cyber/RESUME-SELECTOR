"""Interview recommendation API tests."""
import io

from tests.fixtures.make_test_resume import RESUME_TEXT, make_pdf


def _multipart(client, headers, filename, content):
    boundary = "testbound"
    head = (
        f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="{filename}"\r\n'
        f"Content-Type: application/octet-stream\r\n\r\n"
    ).encode()
    tail = f"\r\n--{boundary}--\r\n".encode()
    body = head + content + tail
    return client.post(
        "/api/resumes/upload",
        headers={**headers, "Content-Type": f"multipart/form-data; boundary={boundary}"},
        content=body,
    )


def _candidate_with_screening(client, auth_headers, tmp_path):
    job = client.post("/api/jobs", headers=auth_headers, json={
        "title": "Full-Stack Engineer",
        "description": "Python FastAPI backend with React frontend, MongoDB storage.",
        "requiredSkills": ["Python", "FastAPI", "MongoDB", "React"],
        "preferredSkills": ["Docker"],
    }).json()["data"]["job"]

    path = tmp_path / "iv_resume.pdf"
    make_pdf(str(path))
    resume_id = _multipart(client, auth_headers, "iv_resume.pdf", path.read_bytes())
    resume_id = resume_id.json()["data"]["resume_id"]

    client.post(f"/api/screening/{job['id']}/{resume_id}", headers=auth_headers)
    cands = client.get(
        "/api/candidates", headers=auth_headers, params={"job_id": job["id"]}
    ).json()["data"]["candidates"]
    return job, cands[0]


def test_generate_interview_recommendation(client, auth_headers, tmp_path):
    job, cand = _candidate_with_screening(client, auth_headers, tmp_path)
    resp = client.post(
        "/api/interviews/generate", headers=auth_headers, json={"candidate_id": cand["id"]}
    )
    assert resp.status_code == 200, resp.text
    rec = resp.json()["data"]["interview_recommendation"]

    assert rec["candidate_id"] == cand["id"]
    assert rec["questions"], "expected personalized questions"
    assert rec["verdict"] in {
        "Strongly Recommended", "Recommended for Interview", "Review", "Not Recommended",
    }
    assert rec["summary"] and rec["suggested_focus"]

    seen_categories = set()
    for q in rec["questions"]:
        assert q["id"] and q["question"]
        assert q["category"] in {
            "Technical", "Coding", "Project", "Skill Gap", "Behavioral", "Situational", "HR",
        }
        assert q["difficulty"] in {"Easy", "Medium", "Hard"}
        seen_categories.add(q["category"])

    # Core categories required by the brief
    assert {"Technical", "Coding", "Behavioral"} <= seen_categories

    # Questions must be grounded in the actual resume (skill referenced)
    tech_text = " ".join(q["question"] for q in rec["questions"] if q["category"] == "Technical")
    assert "Python" in tech_text or "FastAPI" in tech_text


def test_get_interview_by_candidate(client, auth_headers, tmp_path):
    job, cand = _candidate_with_screening(client, auth_headers, tmp_path)
    client.post("/api/interviews/generate", headers=auth_headers, json={"candidate_id": cand["id"]})
    resp = client.get(f"/api/interviews/candidate/{cand['id']}", headers=auth_headers)
    assert resp.status_code == 200
    assert resp.json()["data"]["interview_recommendation"]["questions"]


def test_generate_unknown_candidate_404(client, auth_headers):
    resp = client.post(
        "/api/interviews/generate",
        headers=auth_headers,
        json={"candidate_id": "000000000000000000000000"},
    )
    assert resp.status_code == 404


def test_interviews_require_auth(client):
    assert client.post("/api/interviews/generate", json={"candidate_id": "x"}).status_code == 401
