# FRONTEND ↔ BACKEND API MAP

Discovered by reading `backend/app/main.py`, `backend/app/routes/*`, `backend/app/schemas/*`,
`backend/app/dependencies/auth.py`, and `backend/app/services/*`. The backend is the source of truth.

## Conventions

- **Base URL:** `VITE_API_URL` (default `http://localhost:8000/api`). All routes below are relative to it.
- **Envelope:** every endpoint returns `{ "success": true, "data": <payload> }`.
  Errors return `{ "success": false, "message": "<human readable>", "detail": <optional> }` with proper HTTP status
  (400/401/403/404/409/413/422/500). Raw stack traces are never exposed (central handlers in `app/main.py`).
- **Auth:** JWT bearer. `POST /auth/login` & `/auth/register` return `{ token, user }` **and** set an
  HttpOnly cookie `resumeiq_token` (30 days when "remember me"). Frontend stores the token in
  `localStorage` and sends `Authorization: Bearer <token>`; the cookie is a fallback.
  401 ⇒ frontend clears the token and redirects to Login.

## Authentication

| Method | Endpoint | Auth | Request | Response (`data`) | Frontend |
|---|---|---|---|---|---|
| POST | `/auth/register` | No | `{ name, email, company, password }` (min 6 chars) | `{ token, user{id,name,email,role,company,initials} }` | SignupPage |
| POST | `/auth/login` | No | JSON `{ email, password, rememberMe? }` (also accepts OAuth2 form) | `{ token, user }` | LoginPage (incl. 1-Click Demo) |
| POST | `/auth/logout` | No | — | `{ message }` + clears cookie | AppShell logout |
| GET | `/auth/me` | Yes | — | `{ user }` | AuthContext hydration |
| PUT | `/users/me` | Yes | `{ name?, company? }` | `{ user }` | ProfilePage |
| POST | `/auth/forgot-password` | No | `{ email }` | `{ message, reset_token? }` (token only in dev) | ForgotPasswordPage |
| POST | `/auth/reset-password` | No | `{ token, new_password }` | `{ message }` | ForgotPasswordPage (step 2) |

Notes: roles exist (`recruiter` default, `admin`); `require_role()` dependency available. Jobs enforce
owner-or-admin on GET-by-id/PUT/DELETE. No candidate-role UI (single-recruiter SaaS scope).

## Dashboard

| Method | Endpoint | Auth | Query | Response `data` fields | Frontend |
|---|---|---|---|---|---|
| GET | `/dashboard/stats` | Yes | — | `totalCandidates, totalResumes, totalJobs, resumesScreened, shortlistedCount, interviewsRecommendedCount, averageMatchScore, screeningTrends[{date,screened,shortlisted,avgScore}], matchScoreDistribution[{range,count,color}], topSkillsDistribution[{skill,count,percentage}], commonSkillGaps[{skill,missingCount,impact}], statusBreakdown[{name,value,color}], recentActivity[{candidate,job,score,recommendation,at}]` | DashboardPage (stat cards + recharts trends/distribution + activity feed) |

## Resumes

| Method | Endpoint | Auth | Request | Response `data` | Frontend |
|---|---|---|---|---|---|
| POST | `/resumes/upload` | Yes | multipart `file` (PDF/DOCX ≤ 15 MB), optional `job_id`, `use_ai_extract` | `{ resume_id, file_name, resume: parsed }` | ResumesPage (drag & drop + progress) |
| GET | `/resumes` | Yes | `search?, page?, limit?` | `{ resumes[], total, page, limit }`; each: `id, original_name, file_type, size, uploaded_at, parsed{name,email,phone,location,summary,skills[],education[],experience[],projects[],certifications[],achievements[],years_of_experience,…}` | ResumesPage list |
| GET | `/resumes/{id}` | Yes | `?include_text=true` | `{ resume }` (full parsed + optional raw text) | ResumesPage detail modal, CandidateDetailPage |
| DELETE | `/resumes/{id}` | Yes | — | `{ message }` (also clears screening + candidates) | ResumesPage |
| GET | `/resumes/skills/taxonomy` | No | — | `[ skill, … ]` | (available; used for validation only) |

No re-analyze endpoint exists ⇒ **no re-analyze button**. No resume-file download endpoint ⇒ details shown from parsed data.

## Jobs

| Method | Endpoint | Auth | Request | Response `data` | Frontend |
|---|---|---|---|---|---|
| POST | `/jobs` | Yes | `{ title, description, department?, company?, location?, employment_type?, experience_required?, education_required?, salary_range?, required_skills[], preferred_skills[], status? }` (camelCase aliases accepted) | `{ job }` | JobsPage create modal |
| GET | `/jobs` | Yes | `search?, status?, department?, location?, employment_type?, sort=newest|oldest|title, page, limit` | `{ jobs[], total, page, limit }` | JobsPage, ScreeningPage, JobDetailPage |
| GET | `/jobs/{id}` | Yes | — | `{ job }` (owner or admin) | JobDetailPage |
| PUT | `/jobs/{id}` | Yes | partial same fields | `{ job }` (invalidates cached embedding when content changes) | JobDetailPage edit modal |
| DELETE | `/jobs/{id}` | Yes | — | `{ message }` | JobsPage, JobDetailPage |

## Screening (hybrid ML: semantic + skill + experience + education + project)

| Method | Endpoint | Auth | Request | Response `data` | Frontend |
|---|---|---|---|---|---|
| POST | `/screening/{job_id}/{resume_id}` | Yes | — | `{ screening{scores{overall,semantic,skill,experience,education,project,keyword,certification}, breakdown{skillsMatch,experienceMatch,educationMatch,projectRelevance,certificationRelevance,keywordMatch}, skills{matched[],missing[],additional[]}, skill_gap_percent, strengths[], weaknesses[], explainable_reasoning[{type,title,description}], recommendation, engine}, candidate_id }` | ResumesPage “Screen against job” panel |
| POST | `/screening/job/{job_id}/run` | Yes | `?resume_ids=a,b,c` (omit ⇒ all resumes) | `{ job_id, screened, ranking[] }` | ScreeningPage “Run Screening” |
| GET | `/screening/job/{job_id}` | Yes | `min_score?, recommendation?, page, limit` | `{ results[], total, page, limit }` | (results feed; ranking used instead) |
| GET | `/screening/job/{job_id}/ranking` | Yes | — | `{ job_id, ranking[{id,rank,candidate_id,candidate_name,job_title,scores,breakdown,skills,skill_gap_percent,strengths,weaknesses,explainable_reasoning,recommendation,engine,updated_at}] }` | ScreeningPage ranked list |

Recommendation thresholds (settings): ≥90 Strongly Recommended, ≥80 Recommended for Interview, ≥70 Review, else Not Recommended.

## Candidates

| Method | Endpoint | Auth | Request | Response `data` | Frontend |
|---|---|---|---|---|---|
| GET | `/candidates` | Yes | `search?, job_id?, status?, min_score?, sort=score|name|newest, page, limit` | `{ candidates[{id,name,email,phone,location,job_id,job_title,years_of_experience,match_score,status,interview_recommendation{verdict,score},…}], total, … }` | CandidatesPage, InterviewsPage picker, JobDetailPage candidates tab |
| GET | `/candidates/{id}` | Yes | — | `{ candidate, screening, interview_recommendation, resume{id,original_name,parsed} }` | CandidateDetailPage |
| PUT | `/candidates/{id}/status` | Yes | `{ status }` ∈ Screening, Shortlisted, Interview Recommended, Interviewed, Rejected | `{ message, status }` | CandidatesPage, CandidateDetailPage |
| DELETE | `/candidates/{id}` | Yes | — | `{ message }` | CandidatesPage |

Candidates are created automatically by screening (one per resume+job pair).

## Interviews

| Method | Endpoint | Auth | Request | Response `data` | Frontend |
|---|---|---|---|---|---|
| POST | `/interviews/generate` | Yes | `{ candidate_id }` | `{ interview_recommendation{ id, candidate_id, job_id, verdict, score, summary, suggested_focus, questions[{id,category,difficulty,question,rubric}], generated_by, created_at, updated_at } }` | InterviewsPage, CandidatesPage row action |
| GET | `/interviews/candidate/{candidate_id}` | Yes | — | `{ interview_recommendation }` or 404 if not generated | InterviewsPage |
| GET | `/interviews/{rec_id}` | Yes | — | `{ interview_recommendation }` | (available) |

Question categories: Technical, Coding, Project, Skill Gap, Behavioral, Situational, HR. Difficulty: Easy/Medium/Hard.
**No answer-evaluation endpoint exists ⇒ no evaluation UI (not invented).** Mark-as-completed/favorites are
frontend-local (localStorage) and documented as such.

## Health

| Method | Endpoint | Auth | Response | Frontend |
|---|---|---|---|---|
| GET | `/api/health` | No | `{ status, embedding{backend}, ai{provider…} }` | SettingsPage connection status |

## Deliberately NOT built (no backend support)

- Resume re-analysis endpoint (parsing happens once at upload)
- Interview answer evaluation / scoring
- Bulk candidate import, email notifications, file download endpoints
- Candidate-role portal (backend has recruiter/admin roles only)
