"""End-to-end smoke test against a running server (http://127.0.0.1:8000).

Covers: login, job create (camelCase payload), resume upload, screening,
ranking, interview generation, dashboard stats, unauthorized access.
"""
import io
import json
import sys
import urllib.request

BASE = "http://127.0.0.1:8000"
sys.path.insert(0, "tests")
from fixtures.make_test_resume import RESUME_TEXT, make_pdf  # noqa: E402

PASS, FAIL = 0, []


def req(method, path, token=None, payload=None, raw_body=None, headers=None, expect=200):
    url = BASE + path
    hdrs = dict(headers or {})
    data = None
    if payload is not None:
        data = json.dumps(payload).encode()
        hdrs["Content-Type"] = "application/json"
    if raw_body is not None:
        data = raw_body
    if token:
        hdrs["Authorization"] = f"Bearer {token}"
    r = urllib.request.Request(url, data=data, headers=hdrs, method=method)
    try:
        with urllib.request.urlopen(r) as resp:
            body = json.loads(resp.read().decode())
            status = resp.status
    except urllib.error.HTTPError as e:
        body = json.loads(e.read().decode())
        status = e.code
    ok = status == expect
    if ok:
        global PASS
        PASS += 1
        print(f"  [PASS] {method} {path} -> {status}")
    else:
        FAIL.append((method, path, status, body))
        print(f"  [FAIL] {method} {path} -> {status}: {json.dumps(body)[:200]}")
    return body


print("== AUTH ==")
bad = req("POST", "/api/auth/login", payload={"email": "alexandra.vance@resumeiq.ai", "password": "wrong"}, expect=401)
login = req("POST", "/api/auth/login", payload={"email": "alexandra.vance@resumeiq.ai", "password": "DemoPass2026!", "rememberMe": True})
token = login["data"]["token"]
me = req("GET", "/api/auth/me", token=token)
unauth = req("GET", "/api/jobs", expect=401)

print("== JOBS (camelCase payload as the frontend sends) ==")
job = req("POST", "/api/jobs", token=token, payload={
    "title": "Senior Backend Engineer",
    "department": "Engineering",
    "company": "ResumeIQ Labs",
    "location": "Remote",
    "employmentType": "Full-Time",
    "experienceRequired": "4+ years",
    "educationRequired": "Bachelor degree in Computer Science",
    "salaryRange": "$140k-$180k",
    "description": "Build scalable FastAPI microservices, design MongoDB schemas, deploy with Docker and Kubernetes, and integrate machine learning pipelines for resume screening.",
    "requiredSkills": ["Python", "FastAPI", "MongoDB", "Docker"],
    "preferredSkills": ["Kubernetes", "AWS", "Redis"],
    "status": "Active",
})
job_id = job["data"]["job"]["id"]
assert job["data"]["job"]["required_skills"] == ["Python", "FastAPI", "MongoDB", "Docker"], "camelCase skills not mapped!"
assert job["data"]["job"]["experience_required"] == "4+ years"
lst = req("GET", "/api/jobs?search=backend", token=token)
upd = req("PUT", f"/api/jobs/{job_id}", token=token, payload={"location": "Hybrid - Remote"})

print("== RESUME UPLOAD ==")
buf = io.BytesIO()
make_pdf_to = buf
import fitz  # noqa: E402
doc = fitz.open()
page = doc.new_page()
y = 50
for line in RESUME_TEXT.splitlines():
    page.insert_text((50, y), line, fontsize=9, fontname="helv")
    y += 13
doc.save(buf, close_document := False if hasattr(doc, "__iter__") else None) if False else doc.save(buf)
pdf_bytes = buf.getvalue()
doc.close()

boundary = "XBOUNDARY"
mp = (
    f"--{boundary}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"aarav_sharma_resume.pdf\"\r\n"
    f"Content-Type: application/pdf\r\n\r\n"
).encode() + pdf_bytes + (
    f"\r\n--{boundary}\r\nContent-Disposition: form-data; name=\"job_id\"\r\n\r\n{job_id}\r\n"
    f"--{boundary}--\r\n"
).encode()
up = req("POST", "/api/resumes/upload", token=token, raw_body=mp,
         headers={"Content-Type": f"multipart/form-data; boundary={boundary}"})
resume_id = up["data"]["resume_id"]
assert up["data"]["resume"]["name"] == "Aarav Sharma"
assert "Python" in up["data"]["resume"]["skills"]

print("== INVALID UPLOADS ==")
req("POST", "/api/resumes/upload", token=token, raw_body=b"not a pdf",
    headers={"Content-Type": f"multipart/form-data; boundary={boundary}"}, expect=400)

print("== SCREENING ==")
scr = req("POST", f"/api/screening/{job_id}/{resume_id}", token=token)
s = scr["data"]["screening"]
assert s["skills"]["matched"], "matched skills empty!"
assert "Python" in s["skills"]["matched"]
assert s["skill_gap_percent"] >= 0
run = req("POST", f"/api/screening/job/{job_id}/run", token=token)
rank = req("GET", f"/api/screening/job/{job_id}/ranking", token=token)
assert rank["data"]["ranking"], "ranking empty!"
assert rank["data"]["ranking"][0]["rank"] == 1
results = req("GET", f"/api/screening/job/{job_id}", token=token)

print("== CANDIDATES ==")
cands = req("GET", f"/api/candidates?job_id={job_id}", token=token)
cand_id = cands["data"]["candidates"][0]["id"]
detail = req("GET", f"/api/candidates/{cand_id}", token=token)
st = req("PUT", f"/api/candidates/{cand_id}/status", token=token, payload={"status": "Interviewed"})

print("== INTERVIEWS ==")
iv = req("POST", "/api/interviews/generate", token=token, payload={"candidate_id": cand_id})
rec = iv["data"]["interview_recommendation"]
assert rec["questions"], "no questions generated!"
cats = {q["category"] for q in rec["questions"]}
assert any(c in cats for c in ("Technical", "Coding", "Project"))
iv_get = req("GET", f"/api/interviews/candidate/{cand_id}", token=token)

print("== DASHBOARD ==")
stats = req("GET", "/api/dashboard/stats", token=token)
d = stats["data"]
for key in ("totalCandidates", "totalJobs", "averageMatchScore", "screeningTrends",
            "matchScoreDistribution", "topSkillsDistribution", "statusBreakdown"):
    assert key in d, f"dashboard missing {key}"

print(f"\n{'='*50}\nRESULT: {PASS} passed, {len(FAIL)} failed")
for f in FAIL:
    print("  FAILED:", f[0], f[1], f[2])
sys.exit(1 if FAIL else 0)
