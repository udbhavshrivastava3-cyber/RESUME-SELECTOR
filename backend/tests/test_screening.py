"""Screening + ranking API tests (uses the model loaded by the app lifespan)."""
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


def _make_pdf_bytes(tmp_path):
    path = tmp_path / "screen_resume.pdf"
    make_pdf(str(path))
    return path.read_bytes()


def _setup_job_and_resume(client, auth_headers, tmp_path, required_skills):
    job = client.post("/api/jobs", headers=auth_headers, json={
        "title": "Backend Engineer",
        "description": "Build FastAPI services with MongoDB and Docker deployments.",
        "requiredSkills": required_skills,
        "preferredSkills": [],
        "experienceRequired": "3+ years",
        "educationRequired": "Bachelor's degree",
    }).json()["data"]["job"]

    up = _multipart(client, auth_headers, "screen_resume.pdf", _make_pdf_bytes(tmp_path))
    resume_id = up.json()["data"]["resume_id"]
    return job, resume_id


def test_screen_single_match_and_gap(client, auth_headers, tmp_path):
    job, resume_id = _setup_job_and_resume(
        client, auth_headers, tmp_path,
        ["Python", "FastAPI", "MongoDB", "Docker", "Kubernetes"],
    )
    resp = client.post(
        f"/api/screening/{job['id']}/{resume_id}", headers=auth_headers
    )
    assert resp.status_code == 200
    s = resp.json()["data"]["screening"]

    # Resume HAS Python/FastAPI/MongoDB/Docker; does NOT have Kubernetes
    assert "Python" in s["skills"]["matched"]
    assert "FastAPI" in s["skills"]["matched"]
    assert "Kubernetes" in s["skills"]["missing"]
    assert s["skill_gap_percent"] == 20.0  # 1 missing of 5 required

    scores = s["scores"]
    for key in ("overall", "semantic", "skill", "experience", "education", "project"):
        assert 0 <= scores[key] <= 100
    assert 0 <= scores["overall"]
    assert s["recommendation"] in {
        "Strongly Recommended", "Recommended for Interview", "Review", "Not Recommended",
    }
    # Frontend breakdown shape (mockData screeningBreakdown)
    assert {"skillsMatch", "experienceMatch", "educationMatch",
            "projectRelevance", "certificationRelevance", "keywordMatch"} == set(s["breakdown"].keys())


def test_batch_run_and_ranking_order(client, auth_headers, tmp_path):
    job, resume_id = _setup_job_and_resume(
        client, auth_headers, tmp_path, ["Python", "FastAPI", "MongoDB"]
    )
    run = client.post(f"/api/screening/job/{job['id']}/run", headers=auth_headers)
    assert run.status_code == 200
    assert run.json()["data"]["screened"] >= 1

    ranking = client.get(f"/api/screening/job/{job['id']}/ranking", headers=auth_headers)
    assert ranking.status_code == 200
    rows = ranking.json()["data"]["ranking"]
    assert rows
    # Sorted by overall score desc with rank numbers starting at 1
    scores = [r["scores"]["overall"] for r in rows]
    assert scores == sorted(scores, reverse=True)
    assert rows[0]["rank"] == 1
    for row in rows:
        assert row["recommendation"]
        assert row["candidate_name"]


def test_screening_results_list_filters(client, auth_headers, tmp_path):
    job, resume_id = _setup_job_and_resume(
        client, auth_headers, tmp_path, ["Python", "FastAPI"]
    )
    # Seed one stored screening result for this job first.
    assert client.post(
        f"/api/screening/{job['id']}/{resume_id}", headers=auth_headers
    ).status_code == 200

    lst = client.get(
        f"/api/screening/job/{job['id']}", headers=auth_headers, params={"min_score": 0}
    )
    assert lst.status_code == 200
    data = lst.json()["data"]
    assert data["total"] >= 1
    assert all(r["job_id"] == job["id"] for r in data["results"])


def test_screen_unknown_ids(client, auth_headers):
    assert client.post(
        "/api/screening/000000000000000000000000/000000000000000000000000",
        headers=auth_headers,
    ).status_code == 404


def test_screening_requires_auth(anon_client):
    assert anon_client.post("/api/screening/job/xyz/run").status_code == 401
