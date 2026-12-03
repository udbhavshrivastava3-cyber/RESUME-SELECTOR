# BACKEND_PLAN.md — ResumeIQ FastAPI Backend

Derived **entirely from the existing frontend** (`AI-Resume-Screening-Project/`). This plan supersedes the
earlier Node/Express draft: the implementation is **Python 3.11+ / FastAPI / MongoDB**, per project brief.

---

## 1. Frontend Analysis (inspection results)

### Framework & build tool
- **React 18.3 + Vite 6**, JavaScript, Tailwind CSS, lucide-react, recharts, canvas-confetti.
- **State-based routing** in `App.jsx` (`currentPage` state — no react-router): `landing`, `login`,
  `signup`, `forgot-password`. `dashboard / screen / interviews / candidates / jobs / analytics` are
  navigated to but not yet implemented (fall through to landing), so the backend implements the full
  API surface they will consume.
- Vite dev server default: **http://localhost:5173** (CORS target).

### Forms (exact fields)
| Form | Fields |
|---|---|
| Login | `email`, `password`, `rememberMe` checkbox, "1-Click Demo Login" → `alexandra.vance@resumeiq.ai` / `DemoPass2026!` |
| Signup | `name`, `email`, `company`, `password` (min 6 chars), `agreed` terms checkbox |
| Forgot password | `email` |
| (future) Resume upload | file (PDF/DOCX), optional `job_id` |

### Buttons / actions requiring a backend
- Login submit + demo login → `POST /api/auth/login` (demo recruiter must exist ⇒ seeded).
- Signup → `POST /api/auth/register`. Forgot-password → `POST /api/auth/forgot-password`.
- `AuthContext.logout()` → `POST /api/auth/logout`. `updateProfile` → `PUT /api/users/me`.
- Landing CTAs → future `screen/jobs/candidates/interviews/analytics` pages ⇒ jobs, resumes,
  screening, ranking, interview-recommendation, dashboard APIs built now.

### Data shapes the backend must reproduce (from `src/data/mockData.js`)
- **Job**: `title, department, company, location, employmentType, experienceRequired, educationRequired,
  salaryRange, description, requiredSkills[], preferredSkills[], status, candidatesCount`.
- **Candidate**: `name, email, phone, location, jobId, jobTitle, yearsOfExperience, education,
  currentCompany, currentRole, matchScore, screeningBreakdown{skillsMatch, experienceMatch,
  educationMatch, projectRelevance, certificationRelevance, keywordMatch},
  skills{matched[], missing[], additional[]}, explainableReasoning[{type: positive|neutral|negative,
  title, description}], interviewRecommendation{verdict, score, summary, suggestedFocus},
  interviewQuestions[{id, category, difficulty, question, rubric}], status
  (Shortlisted | Interview Recommended | Interviewed | Screening | Rejected), appliedDate`.
- **Analytics**: totals, averageMatchScore, screeningTrends (per-day screened/shortlisted/avgScore),
  matchScoreDistribution (5 buckets), topSkillsDistribution, commonSkillGaps, statusBreakdown.
- **Verdict vocabulary** (frontend strings): `Strongly Recommended`, `Recommended for Interview`,
  `Review`, `Not Recommended` (mock also shows "Not Recommended for Senior Role"; backend uses the
  4 canonical values).
- **User**: `id, name, email, role, company, initials` (role is a *job title* string in the UI, e.g.
  "Lead Technical Recruiter"; the backend's `role` enum is the access-control role).

### Current API usage
- **None.** No `fetch`/`axios` calls; auth/notifications live in `localStorage`
  (`resumeiq_user`, `resumeiq_auth`, `resumeiq_notifications`). Integration therefore means adding a
  `src/services/api.js` layer and rewiring `AuthContext` to it (same exported interface — no UI change).

---

## 2. Backend Architecture

```
React (Vite :5173)
   │  fetch + Bearer JWT  (src/services/api.js)
   ▼
FastAPI (:8000)  ── routes/{auth,jobs,resumes,candidates,screening,interviews,dashboard,users}
   │                   │
   │                   ├─ services: resume_parser → resume_extractor → skill_extractor
   │                   │           embedding_service → matching_service → ranking_service
   │                   │           interview_service → ai_service (pluggable LLM, optional)
   │                   ├─ ml: preprocessing, feature_engineering, similarity, ranking
   │                   └─ utils: security (JWT/bcrypt), file_utils, validators
   ▼
MongoDB (motor) — users, jobs, resumes, candidates, screening_results, interview_recommendations
```

- **Sync ML in threadpool, async Mongo**: embeddings/matching run via `asyncio.to_thread`;
  Mongo access through **Motor** (async PyMongo).
- **Models loaded once** at app startup (FastAPI `lifespan`): Sentence Transformer
  `all-MiniLM-L6-v2` + NLTK data; reused for every request. Resume/job embeddings are cached in
  MongoDB and recomputed only when text changes (`content_hash`).
- **Graceful degradation**: if `sentence-transformers` model download is unavailable at startup, the
  backend falls back to TF-IDF (scikit-learn) semantic vectors — matching still works offline.
- **Optional LLM**: `ai_service.py` talks to any OpenAI-compatible endpoint (`AI_API_KEY`,
  `AI_BASE_URL`, `AI_MODEL`). Without a key it uses the deterministic interview-question engine.
- Response envelope: `{"success": true, "data": ...}` / `{"success": false, "message": "..."}`.
- Centralized exception handlers; no stack traces/secrets leaked; Pydantic validation everywhere.

---

## 3. Database Collections (MongoDB)

| Collection | Key fields | Indexes |
|---|---|---|
| `users` | name, email (unique), password_hash, role (`recruiter`/`admin`), company | email unique |
| `jobs` | title, department, company, location, employment_type, experience_required, education_required, salary_range, description, required_skills[], preferred_skills[], status, created_by, content_hash | status; text(title+skills); created_at |
| `resumes` | filename, original_name, file_type, size, extracted_text, content_hash, parsed{name, email, phone, location, skills, programming_languages, frameworks, tools, education, experience, projects, certifications, achievements, job_titles, companies, summary}, embedding (list), embedding_model, uploaded_by | email; content_hash; uploaded_at |
| `candidates` | resume_id, job_id, name, email, phone, location, job_title, years_of_experience, education, current_company, current_role, match_score, status, applied_date, created_by | (job_id, status); match_score |
| `screening_results` | job_id, resume_id, candidate_id (unique compound), scores{overall, semantic, skill, experience, education, project, keyword, certification}, breakdown (frontend 6-key shape), skills{matched, missing, additional}, skill_gap_percent, strengths[], weaknesses[], explainable_reasoning[], recommendation, engine | unique (job_id, resume_id) |
| `interview_recommendations` | candidate_id, job_id, unique, verdict, score, summary, suggested_focus, questions[{id, category, difficulty, question, rubric}], generated_by | unique candidate_id |

No duplicate storage: candidates reference resumes; screening results reference both.

---

## 4. API Endpoints (all under `/api`)

```
AUTH
POST   /api/auth/register              name, email, company, password → {token, user}
POST   /api/auth/login                 OAuth2 form OR JSON; rememberMe → {token, user}
POST   /api/auth/logout                invalidate (client clears token; stateless JWT)
GET    /api/auth/me                    current user
PUT    /api/users/me                   update name/company
POST   /api/auth/forgot-password       issues dev reset token (no mailer)
POST   /api/auth/reset-password        token + new password

RESUMES
POST   /api/resumes/upload             multipart file (pdf/docx, ≤15MB) + optional job_id
GET    /api/resumes                    list (search, job_id, page/limit)
GET    /api/resumes/{id}               parsed structured data
DELETE /api/resumes/{id}
GET    /api/resumes/skills/taxonomy    full skill taxonomy (extendable via data/skills_taxonomy.json)

JOBS
POST   /api/jobs                       create (recruiter/admin)
GET    /api/jobs                       list (search, status, department, location, sort, page)
GET    /api/jobs/{id}                  detail (+candidates_count)
PUT    /api/jobs/{id}                  update (owner/admin; re-embeds on content change)
DELETE /api/jobs/{id}                  delete (owner/admin)

SCREENING
POST   /api/screening/{job_id}/{resume_id}        score one resume vs job (cached in Mongo)
POST   /api/screening/job/{job_id}/run            batch-screen all resumes (or ?resume_ids=)
GET    /api/screening/job/{job_id}                results list (filters, pagination)
GET    /api/screening/job/{job_id}/ranking        ranked candidates with rank numbers

CANDIDATES
GET    /api/candidates                      list (search, job_id, status, min_score, sort)
GET    /api/candidates/{id}                 detail incl. screening + interview data
PUT    /api/candidates/{id}/status          update pipeline status
DELETE /api/candidates/{id}

INTERVIEWS
POST   /api/interviews/generate             {candidate_id} → questions + verdict/summary/focus
GET    /api/interviews/candidate/{id}       fetch existing recommendation
GET    /api/interviews/{id}                 by id

DASHBOARD
GET    /api/dashboard/stats                 frontend platformAnalytics shape

HEALTH
GET    /health | /api/health                liveness + model status
```

---

## 5. ML Pipeline

1. **Text extraction** — PyMuPDF (`fitz`) for PDF, `python-docx` for DOCX.
2. **Preprocessing** (`ml/preprocessing.py`) — lowercase, noise/URL/email masking (preserving email
   for parsing), NLTK tokenization, stopword handling (kept for semantic text, removed for keyword
   analysis), lemma-lite normalization, section detection (Summary/Education/Experience/Projects/
   Skills/Certifications).
3. **Structured extraction** (`services/resume_extractor.py`) — regex + section-aware parsing for
   name (header heuristics), email, phone, links, education (degree/university/year), experience
   (titles/companies/dates → years-of-experience estimate), projects, certifications, achievements.
   **Never fabricates** — absent fields stay empty.
4. **Skill extraction** (`services/skill_extractor.py`) — a ~250-skill taxonomy
   (`app/data/skills_taxonomy.json`, user-extendable without code changes) across programming, web,
   data, AI/ML, cloud/DevOps, and soft categories. Matching combines: exact/alias matching with
   word-boundary regex, fuzzy fallback (rapidfuzz ≥ 92), and **semantic verification** with the
   sentence-transformer (skill-name↔text similarity ≥ 0.62) so non-keyword phrasings still match.
   Categorizes into programming_languages / frameworks / tools / domains.
5. **Embeddings** (`services/embedding_service.py`) — `all-MiniLM-L6-v2` (384-dim, fast, local);
   embeddings cached in Mongo keyed by `content_hash`; batch encode; TF-IDF fallback.
6. **Hybrid matching** (`services/matching_service.py`, `ml/similarity.py`,
   `ml/feature_engineering.py`) —
   `overall = 0.40·semantic + 0.30·skill + 0.15·experience + 0.10·education + 0.05·project`
   (weights via env). Plus keyword-match and certification sub-scores to fill the frontend's
   6-key `screeningBreakdown`. Cosine similarity on normalized vectors; skill-gap % = missing/required.
7. **Ranking** (`ml/ranking.py`, `services/ranking_service.py`) — sort by overall score (stable
   tie-break on skill score), assign `rank`, map score→verdict with configurable thresholds:
   `≥90 Strongly Recommended · ≥80 Recommended for Interview · ≥70 Review · else Not Recommended`.
   Candidate `status` is set accordingly (Shortlisted ≥90, Interview Recommended ≥80, else Screening).

## 6. AI Pipeline (interview recommendation)

`interview_service.py` builds question categories from **actual** resume content:
Technical (matched skills, difficulty scaled by match score), Project (only from parsed projects,
referencing company/name), Skill-Gap (missing required skills), Behavioral, Situational (job
context). Each question carries `id, category, difficulty (Easy/Medium/Hard), question, rubric`.
If `AI_API_KEY` is configured, `ai_service.py` prompts an OpenAI-compatible LLM with the structured
resume + job JSON and validates/repairs the JSON response; the deterministic engine is always the
fallback. Candidate analysis (`strengths`, `weaknesses`, `summary`, `suggested_focus`) follows the
same pattern. No fabricated employers/projects — questions quote resume facts.

## 7. Authentication Flow

- `register` → bcrypt-hash → user doc → JWT (HS256, 7d). `login` accepts OAuth2 form (Swagger
  "Authorize") or JSON `{email, password, remember_me}`.
- `OAuth2PasswordBearer` dependency `get_current_user`; `require_role("admin")` for destructive ops.
- Frontend stores token in `localStorage['resumeiq_token']` and sends `Authorization: Bearer`.
- Demo recruiter seeded at startup (dev only): `alexandra.vance@resumeiq.ai` / `DemoPass2026!`.

## 8. Frontend Integration Plan (minimal, non-destructive)

- **New** `src/services/api.js`: fetch wrapper, `VITE_API_URL` (default `http://localhost:8000/api`),
  token persistence, normalized errors.
- **Rewire** `src/context/AuthContext.jsx` to real API — identical exported interface
  (`login/signup/logout/updateProfile`, `user`, `isAuthenticated`), keeps `resumeiq_user` /
  `resumeiq_auth` keys, hydrates via `GET /api/auth/me` on mount; demo login now hits the backend
  (seeded demo account). Loading states already exist in the pages.
- **Add** `.env.example` with `VITE_API_URL=http://localhost:8000/api`.
- No other UI changes; mock data stays as fallback demo content for unimplemented pages.

## 9. Testing

pytest + FastAPI `TestClient` (httpx), Mongo via `mongomock-motor`-style isolation (dedicated
`resumeiq_test` DB): auth (register/login/me/roles/wrong-password), resume upload (PDF/DOCX/invalid
type/oversize), extraction & skill extraction, taxonomy, job CRUD, embedding, matching, ranking,
interview generation, dashboard, unauthorized access.

## 10. Security & Ops

- bcrypt passlib hashing; JWT HS256; file type/size validation (magic-byte sniff for PDF/ZIP);
  safe filenames; CORS restricted to `FRONTEND_URL` (no `*`); `.env` git-ignored; errors centralized;
  no stack traces/secrets in responses; `/docs` enabled with tags and descriptions.
