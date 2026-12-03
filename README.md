# ResumeIQ — AI Resume Screening & Interview Recommendation System

An AI/ML-powered recruitment platform: recruiters create jobs, upload candidate resumes (PDF/DOCX), and get **hybrid ML screening scores, candidate rankings, skill-gap analysis, and personalized AI-grounded interview questions** — all through a React frontend backed by a Python FastAPI backend.

| Layer | Tech |
|---|---|
| Frontend | React 18 + Vite, Tailwind CSS |
| Backend | Python 3.11+, FastAPI, Uvicorn, Pydantic v2, Motor (async MongoDB) |
| ML | sentence-transformers (`all-MiniLM-L6-v2`), scikit-learn (TF-IDF fallback), NumPy, NLTK |
| Resume parsing | PyMuPDF (PDF), python-docx (DOCX), rapidfuzz |
| Auth | JWT (PyJWT) + bcrypt, OAuth2 password flow |
| AI/LLM | Optional, provider-independent (OpenAI-compatible); deterministic engine used when unset |

---

## 📂 Project Structure

```text
AI-Resume-Screening-Project/
├── index.html                  # Frontend entry (React + Vite)
├── vite.config.js
├── src/                        # Existing frontend (unchanged UI)
│   ├── components/  pages/  context/  services/
│   └── services/api.js         # Frontend → backend API client
│
└── backend/
    ├── app/
    │   ├── main.py             # FastAPI app, lifespan (loads ML model once), CORS, error handlers
    │   ├── config/             # settings.py (.env), database.py (Motor, indexes)
    │   ├── models/             # MongoDB document helpers & normalization
    │   ├── schemas/            # Pydantic request/response models
    │   ├── routes/             # auth, jobs, resumes, screening, candidates, interviews, dashboard
    │   ├── services/           # resume_parser, resume_extractor, skill_extractor,
    │   │                       # embedding_service, matching_service, ranking_service,
    │   │                       # interview_service, ai_service
    │   ├── ml/                 # preprocessing, feature_engineering, similarity, ranking
    │   ├── utils/              # security (JWT/bcrypt), file_utils, validators, errors
    │   └── dependencies/       # auth.py (get_current_user)
    ├── app/data/               # skills_taxonomy.json (extendable without code changes)
    ├── tests/                  # pytest suite (51 tests) + e2e smoke script
    ├── uploads/                # Uploaded resumes (gitignored)
    ├── models_dir/             # Local sentence-transformers cache (gitignored)
    ├── requirements.txt
    └── .env / .env.example
```

---

## 🚀 Installation

### 1. Prerequisites
- **Python 3.11+** ([python.org](https://www.python.org/downloads/))
- **MongoDB** running locally on `27017` ([install guide](https://www.mongodb.com/docs/manual/installation/)) — or any `MONGODB_URI` (Atlas works too)
- **Node.js 18+** for the frontend

### 2. Backend setup (Windows)

```bat
cd backend

python -m venv venv
venv\Scripts\activate

pip install -r requirements.txt
```

> macOS/Linux: `python3 -m venv venv && source venv/bin/activate`

Configure environment (first time only):

```bat
copy .env.example .env
```

Then edit `backend/.env` — at minimum set `JWT_SECRET` to a long random string. The defaults work for local dev (local MongoDB, port 8000, frontend on 5173).

### 3. Start the backend

```bat
uvicorn app.main --reload --port 8000
```

On startup the app:
1. Connects to MongoDB and ensures indexes,
2. Loads the **sentence-transformer model once** into memory (first run downloads `all-MiniLM-L6-v2` to `backend/models_dir/`),
3. Seeds the demo recruiter (see below) if `SEED_DEMO_DATA=true`.

Verify: open **http://localhost:8000/docs** — interactive Swagger UI.

### 4. Frontend setup

```bat
cd ..        (project root)
npm install
```

Create `.env` in the project root (optional — this is the default):

```env
VITE_API_URL=http://localhost:8000/api
```

Start it:

```bat
npm run dev
```

Open **http://localhost:5173**.

### 5. Demo login

The backend seeds a demo recruiter on first start (when `SEED_DEMO_DATA=true`):

| Email | Password |
|---|---|
| `alexandra.vance@resumeiq.ai` | `DemoPass2026!` |

The frontend's **1-Click Demo Login** button uses these credentials. You can also sign up normally via **POST /api/auth/register**.

---

## 🔐 Environment Variables (backend/.env)

```env
# Server
HOST=0.0.0.0
PORT=8000
DEBUG=true

# Database
MONGODB_URI=mongodb://127.0.0.1:27017
DATABASE_NAME=resumeiq

# Auth
JWT_SECRET=change-me-to-a-long-random-string
JWT_ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=10080

# CORS (comma-separated list — never use "*" in production)
FRONTEND_URL=http://localhost:5173,http://127.0.0.1:5173

# Uploads
UPLOAD_DIR=uploads
MAX_FILE_SIZE_MB=15

# ML
EMBEDDING_MODEL=all-MiniLM-L6-v2
TRANSFORMERS_CACHE=models_dir

# Hybrid match weights (sum ≈ 1.0)
MATCH_SEMANTIC_WEIGHT=0.40
MATCH_SKILL_WEIGHT=0.30
MATCH_EXPERIENCE_WEIGHT=0.15
MATCH_EDUCATION_WEIGHT=0.10
MATCH_PROJECT_WEIGHT=0.05

# Recommendation thresholds (0–100)
THRESHOLD_STRONGLY_RECOMMEND=90
THRESHOLD_RECOMMEND=80
THRESHOLD_REVIEW=70

# Optional LLM (any OpenAI-compatible provider). Empty → deterministic engine.
AI_API_KEY=
AI_BASE_URL=
AI_MODEL=
AI_TIMEOUT_SECONDS=30
```

**Never commit `.env`** — it is gitignored.

---

## 🧠 AI/ML Pipeline

### Resume ingestion
```
Upload (PDF/DOCX) → validate type & size → text extraction (PyMuPDF / python-docx)
→ text cleaning → NLP preprocessing (NLTK tokenize, section detection)
→ structured extraction (name, email, phone, education, experience, projects, certifications)
→ skill extraction (taxonomy + fuzzy matching + section-aware NLP, not naive `if "python" in text`)
→ stored in MongoDB (resumes collection, with content hash for cache invalidation)
```

### Semantic matching & hybrid scoring
```
Resume text ──► Sentence Transformer ──► resume embedding ─┐
                                                           ├─► cosine similarity ──► semantic score
Job description ──► Sentence Transformer ──► job embedding ┘
                                                          +
Structured features: skill match, experience match, education match,
                     project relevance, certifications, keyword overlap
                                                          ↓
            Final Score = Σ(weight × feature) × 100      (weights configurable via .env)
                                                          ↓
            Recommendation: ≥90 Strongly Recommend · ≥80 Recommend · ≥70 Review · <70 Low Match
```

- The embedding model loads **once** at app startup (FastAPI lifespan) and is reused for every request.
- Resume and job embeddings are **cached in MongoDB** keyed by content hash — recomputed only when the content changes.
- If `sentence-transformers` is unavailable, the service falls back to a **TF-IDF + SVD semantic approximation** so the app still runs offline.

### Skill taxonomy
Lives in `backend/app/data/skills_taxonomy.json` (programming, web, databases, AI/ML, cloud/DevOps, tools, soft skills…). **Extend it by editing the JSON — no code changes needed.** `GET /api/resumes/skills/taxonomy` returns the active taxonomy.

### Interview recommendation engine
Deterministic, **resume-grounded** question generation (no fabricated projects/experience):
- Technical questions from the candidate's *actual* skills (difficulty scaled by proficiency signals),
- Coding questions from the candidate's primary programming languages,
- Project questions referencing *real* projects from the resume,
- Behavioral / situational / HR questions tailored to the target job's seniority & stack,
- Verdict + suggested focus derived from the match score and skill gaps.

Setting `AI_API_KEY`/`AI_BASE_URL`/`AI_MODEL` enables LLM enrichment (provider-independent, OpenAI-compatible chat API) for question polishing and candidate analysis — routes never change; the engine is swapped inside `ai_service.py`.

---

## 🗄️ Database Collections (MongoDB)

| Collection | Purpose |
|---|---|
| `users` | Accounts (bcrypt password hashes, role) |
| `resumes` | Uploaded resumes: file metadata, parsed structured data, raw text, content hash |
| `candidates` | One per resume per owner; pipeline status |
| `jobs` | Job postings + required/preferred skills + content hash |
| `screening_results` | Per (job, resume) match scores, breakdowns, skill gaps |
| `interview_recommendations` | Generated question sets per candidate |
| `embeddings_cache` | Cached resume/job vectors keyed by content hash |

Useful indexes are created automatically at startup (`database.py`).

---

## 📡 API Overview

Interactive docs: **http://localhost:8000/docs** (Swagger) · `/redoc`

All responses use a consistent envelope: `{"success": true, "data": {...}}` or `{"success": false, "message": "...", "detail": ...}`.

### Auth (`/api/auth`)
| Method | Path | Description |
|---|---|---|
| POST | `/register` | Create recruiter account (name, email, company, password) |
| POST | `/login` | Login (JSON or OAuth2 form) → `{token, user}` |
| POST | `/logout` | Stateless logout, clears auth cookie |
| GET | `/me` | Current user |
| POST | `/forgot-password` | Issue reset token (returned in dev) |
| POST | `/reset-password` | Reset with token |

### Jobs (`/api/jobs`)
| Method | Path | Description |
|---|---|---|
| POST | `/` | Create job |
| GET | `/` | List jobs (filters: search, status, employment type) |
| GET | `/{job_id}` | Job detail |
| PUT | `/{job_id}` | Update job |
| DELETE | `/{job_id}` | Delete job (owner/admin) |

### Resumes (`/api/resumes`)
| Method | Path | Description |
|---|---|---|
| POST | `/upload` | Upload PDF/DOCX → parse + extract + store |
| GET | `/` | List uploaded resumes |
| GET | `/skills/taxonomy` | Active skill taxonomy |
| GET | `/{resume_id}` | Parsed resume (`?include_text=true` for raw text) |
| DELETE | `/{resume_id}` | Delete resume + artifacts |

### Screening (`/api/screening`)
| Method | Path | Description |
|---|---|---|
| POST | `/{job_id}/{resume_id}` | Screen one resume against one job |
| POST | `/job/{job_id}/run` | Batch-screen (`?resume_ids=a,b,c` optional) |
| GET | `/job/{job_id}` | Stored results (filters) |
| GET | `/job/{job_id}/ranking` | Ranked candidates with rank numbers |

### Candidates (`/api/candidates`)
| Method | Path | Description |
|---|---|---|
| GET | `/` | List candidates |
| GET | `/{candidate_id}` | Detail incl. screening + interview data |
| PUT | `/{candidate_id}/status` | Update pipeline status |
| DELETE | `/{candidate_id}` | Remove candidate |

### Interviews (`/api/interviews`)
| Method | Path | Description |
|---|---|---|
| POST | `/generate` | Generate questions for `{candidate_id}` |
| GET | `/candidate/{candidate_id}` | Stored recommendation |
| GET | `/{rec_id}` | Recommendation by id |

### Dashboard (`/api/dashboard`)
| Method | Path | Description |
|---|---|---|
| GET | `/stats` | Totals, average match score, trends, pipeline breakdown |

Health: `GET /health` and `GET /api/health`.

---

## 🧪 Testing

```bat
cd backend
venv\Scripts\activate
pytest
```

**51 tests** across: auth (register/login/me/bad credentials), jobs CRUD + ownership, resume upload/extraction/skill taxonomy, ML units (preprocessing, similarity, weights), screening + ranking, interview generation, dashboard, invalid files, and unauthorized access.

Tests use an isolated `resumeiq_test` database (dropped before/after), so local dev data is untouched.

Full-stack smoke test (requires backend running on :8000 and MongoDB):

```bat
python tests\smoke_e2e.py
```

---

## 🧰 Tech Stack & Models

| Component | Choice | Why |
|---|---|---|
| Embeddings | `all-MiniLM-L6-v2` (sentence-transformers) | Fast, lightweight (80 MB), strong sentence-level semantics; runs on CPU |
| Fallback | TF-IDF (scikit-learn) | Zero-download offline mode |
| NLP | NLTK tokenization/stopwords | Light, reliable preprocessing |
| Fuzzy matching | rapidfuzz | Skill alias resolution ("js" → "JavaScript") |
| PDF / DOCX | PyMuPDF, python-docx | Best-in-class local text extraction |
| Auth | PyJWT + bcrypt | Stateless JWT, salted hashes |

---

## 📋 Development Notes

- **CORS** is restricted to `FRONTEND_URL` origins (no wildcard).
- **Errors** are centralized: no stack traces or secrets leak to clients.
- **File validation**: type (PDF/DOCX) and size (`MAX_FILE_SIZE_MB`) enforced; everything is checked before parsing.
- Uploaded files and model caches are **gitignored**.
- `BACKEND_PLAN.md` documents the original frontend analysis and backend design.
