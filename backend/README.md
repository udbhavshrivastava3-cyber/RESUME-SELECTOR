# ResumeIQ Backend (FastAPI + AI/ML)

FastAPI backend for the AI Resume Screening & Interview Recommendation System. Full project documentation lives in the **root [README.md](../README.md)**.

## Quick start

```bat
cd backend
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt

copy .env.example .env      (then set JWT_SECRET)

uvicorn app.main --reload --port 8000
```

- Swagger docs: **http://localhost:8000/docs**
- Health: `GET /api/health`
- Demo login (seeded): `alexandra.vance@resumeiq.ai` / `DemoPass2026!`

## Tests

```bat
pytest
```

51 tests, isolated `resumeiq_test` database. E2E smoke script (backend running): `python tests\smoke_e2e.py`.

## Notes

- MongoDB must be reachable at `MONGODB_URI` (default `mongodb://127.0.0.1:27017`).
- The embedding model loads **once** at startup (first run downloads `all-MiniLM-L6-v2` to `models_dir/`); TF-IDF fallback if unavailable.
- All configuration via `.env` — see `.env.example`. Never commit `.env`.
- CORS restricted to `FRONTEND_URL` origins.
