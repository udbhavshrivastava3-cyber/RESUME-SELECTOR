"""Job CRUD tests (camelCase payloads exactly as the frontend sends them)."""
import uuid


JOB = {
    "title": "ML Platform Engineer",
    "department": "Engineering",
    "company": "ResumeIQ Labs",
    "location": "Remote",
    "employmentType": "Full-Time",
    "experienceRequired": "3+ years",
    "educationRequired": "Bachelor's in Computer Science",
    "salaryRange": "$120k-$160k",
    "description": "Build ML serving infrastructure with Python, FastAPI and Kubernetes.",
    "requiredSkills": ["Python", "FastAPI", "Docker"],
    "preferredSkills": ["Kubernetes", "AWS"],
    "status": "Active",
}


def _create_job(client, headers, **overrides):
    payload = {**JOB, "title": f"{JOB['title']} {uuid.uuid4().hex[:6]}", **overrides}
    resp = client.post("/api/jobs", headers=headers, json=payload)
    assert resp.status_code == 200, resp.text
    return payload, resp.json()["data"]["job"]


def test_create_job_camel_case(client, auth_headers):
    payload, job = _create_job(client, auth_headers)
    # camelCase fields must map to snake_case storage
    assert job["required_skills"] == ["Python", "FastAPI", "Docker"]
    assert job["preferred_skills"] == ["Kubernetes", "AWS"]
    assert job["employment_type"] == "Full-Time"
    assert job["experience_required"] == "3+ years"
    assert job["education_required"] == "Bachelor's in Computer Science"
    assert job["salary_range"] == "$120k-$160k"


def test_create_job_snake_case_also_accepted(client, auth_headers):
    resp = client.post("/api/jobs", headers=auth_headers, json={
        "title": "Backend Engineer",
        "description": "Works on FastAPI services and MongoDB data models.",
        "employment_type": "Contract",
        "required_skills": ["Python", "MongoDB"],
    })
    assert resp.status_code == 200
    job = resp.json()["data"]["job"]
    assert job["employment_type"] == "Contract"
    assert job["required_skills"] == ["Python", "MongoDB"]


def test_create_job_validation(client, auth_headers):
    resp = client.post("/api/jobs", headers=auth_headers, json={"title": "No desc"})
    assert resp.status_code == 422


def test_list_jobs_search(client, auth_headers):
    _create_job(client, auth_headers, title="Kubernetes Wrangler")
    resp = client.get("/api/jobs", headers=auth_headers, params={"search": "Kubernetes Wrangler"})
    assert resp.status_code == 200
    titles = [j["title"] for j in resp.json()["data"]["jobs"]]
    assert any("Kubernetes Wrangler" in t for t in titles)


def test_get_update_delete_job(client, auth_headers):
    _, job = _create_job(client, auth_headers)
    jid = job["id"]

    got = client.get(f"/api/jobs/{jid}", headers=auth_headers)
    assert got.status_code == 200

    upd = client.put(f"/api/jobs/{jid}", headers=auth_headers, json={"location": "Hybrid"})
    assert upd.status_code == 200
    assert upd.json()["data"]["job"]["location"] == "Hybrid"

    dele = client.delete(f"/api/jobs/{jid}", headers=auth_headers)
    assert dele.status_code == 200
    assert client.get(f"/api/jobs/{jid}", headers=auth_headers).status_code == 404


def test_job_ownership_enforced(client, auth_headers, second_user_headers):
    _, job = _create_job(client, auth_headers)
    # Another recruiter cannot update/delete someone else's job
    assert client.put(
        f"/api/jobs/{job['id']}", headers=second_user_headers, json={"location": "X"}
    ).status_code == 403
    assert client.delete(
        f"/api/jobs/{job['id']}", headers=second_user_headers
    ).status_code == 403


def test_jobs_require_auth(anon_client):
    assert anon_client.get("/api/jobs").status_code == 401
