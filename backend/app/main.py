"""ResumeIQ FastAPI application entrypoint."""
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.config.database import MongoManager, get_db
from app.config.settings import settings
from app.utils.errors import APIError, ok
from app.utils.security import hash_password

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("resumeiq")

DESCRIPTION = """
AI Resume Screening & Interview Recommendation API.

* Upload resumes (PDF/DOCX) → NLP parsing + skill extraction
* Create jobs → hybrid ML screening (semantic + structured features)
* Candidate ranking with explainable scoring
* AI-grounded interview question generation

AI LLM provider is optional — deterministic engines work fully offline.
"""


@asynccontextmanager
async def lifespan(app: FastAPI):
    # --- startup ---
    db = await MongoManager.connect()
    logger.info("MongoDB connected: %s/%s", settings.MONGODB_URI, settings.DATABASE_NAME)

    # Load ML model ONCE (sentence-transformers, TF-IDF fallback)
    from app.services.embedding_service import embedding_service

    backend = await _load_model()
    logger.info("Embedding backend: %s", backend)

    # LLM layer is always-on: retries + model failover inside ai_service.
    from app.services.ai_service import ai_service

    logger.info("AI provider: %s", ai_service.resilience_status())

    if settings.SEED_DEMO_DATA:
        await _seed_demo(db)

    yield

    # --- shutdown ---
    await MongoManager.close()
    logger.info("MongoDB connection closed.")


async def _load_model() -> str:
    import asyncio

    from app.services.embedding_service import embedding_service

    return await asyncio.to_thread(embedding_service.load)


async def _seed_demo(db) -> None:
    """Seed the demo recruiter so the frontend 1-Click Demo Login works."""
    existing = await db.users.find_one({"email": settings.DEMO_EMAIL})
    if existing:
        return
    await db.users.insert_one({
        "name": "Alexandra Vance",
        "email": settings.DEMO_EMAIL,
        "password_hash": hash_password(settings.DEMO_PASSWORD),
        "role": "recruiter",
        "company": "Apex Talent Solutions",
        "created_at": __import__("datetime").datetime.now(__import__("datetime").timezone.utc),
    })
    logger.info("Seeded demo recruiter %s", settings.DEMO_EMAIL)


app = FastAPI(
    title="ResumeIQ API",
    description=DESCRIPTION,
    version="1.0.0",
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
)

# CORS: restricted to the configured frontend origins (no wildcard in prod).
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ---- Routers ----
from app.routes.auth import router as auth_router, users_router  # noqa: E402
from app.routes.candidates import router as candidates_router  # noqa: E402
from app.routes.dashboard import router as dashboard_router  # noqa: E402
from app.routes.interviews import router as interviews_router  # noqa: E402
from app.routes.jobs import router as jobs_router  # noqa: E402
from app.routes.resumes import router as resumes_router  # noqa: E402
from app.routes.screening import router as screening_router  # noqa: E402

app.include_router(auth_router)
app.include_router(users_router)
app.include_router(resumes_router)
app.include_router(jobs_router)
app.include_router(screening_router)
app.include_router(candidates_router)
app.include_router(interviews_router)
app.include_router(dashboard_router)


@app.get("/health", tags=["Health"], description="Liveness probe.")
@app.get("/api/health", tags=["Health"], description="Liveness probe.")
async def health():
    from app.services.ai_service import ai_service
    from app.services.embedding_service import embedding_service

    return ok({
        "status": "healthy",
        "embedding": embedding_service.info(),
        "ai": ai_service.resilience_status(),
    })


# ---- Centralized error handling (no stack traces / secrets leak) ----
@app.exception_handler(StarletteHTTPException)
async def http_error_handler(request: Request, exc: StarletteHTTPException):
    """HTTPException (401/403/404/409/413/422/...) → consistent envelope."""
    message = exc.detail if isinstance(exc.detail, str) else "Request failed."
    return JSONResponse(
        status_code=exc.status_code,
        headers=getattr(exc, "headers", None),
        content={
            "success": False,
            "message": message,
            "detail": None if isinstance(exc.detail, str) else exc.detail,
        },
    )


@app.exception_handler(APIError)
async def api_error_handler(request: Request, exc: APIError):
    return JSONResponse(
        status_code=exc.status_code,
        content={"success": False, "message": exc.message, "detail": exc.detail},
    )


@app.exception_handler(RequestValidationError)
async def validation_handler(request: Request, exc: RequestValidationError):
    return JSONResponse(
        status_code=422,
        content={"success": False, "message": "Validation error.", "detail": exc.errors()},
    )


@app.exception_handler(Exception)
async def unhandled_handler(request: Request, exc: Exception):
    logger.exception("Unhandled error: %s", exc)
    return JSONResponse(
        status_code=500,
        content={"success": False, "message": "Internal server error."},
    )
