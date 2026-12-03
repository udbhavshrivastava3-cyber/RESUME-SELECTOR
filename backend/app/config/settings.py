"""Application settings loaded from environment / .env file."""
import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent.parent  # backend/
load_dotenv(BASE_DIR / ".env")


def _bool(val, default: bool = False) -> bool:
    if val is None or val == "":
        return default
    return str(val).strip().lower() in ("1", "true", "yes", "on")


def _float(val, default: float) -> float:
    try:
        return float(val)
    except (TypeError, ValueError):
        return default


def _int(val, default: int) -> int:
    try:
        return int(val)
    except (TypeError, ValueError):
        return default


class Settings:
    """Central configuration; every value overridable via .env."""

    # Server
    HOST: str = os.getenv("HOST", "0.0.0.0")
    PORT: int = _int(os.getenv("PORT"), 8000)
    DEBUG: bool = _bool(os.getenv("DEBUG"), True)

    # Database
    MONGODB_URI: str = os.getenv("MONGODB_URI", "mongodb://127.0.0.1:27017")
    DATABASE_NAME: str = os.getenv("DATABASE_NAME", "resumeiq")

    # Auth
    JWT_SECRET: str = os.getenv("JWT_SECRET", "dev-only-secret-change-me")
    JWT_ALGORITHM: str = os.getenv("JWT_ALGORITHM", "HS256")
    ACCESS_TOKEN_EXPIRE_MINUTES: int = _int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES"), 60 * 24 * 7)

    # CORS
    FRONTEND_URL: str = os.getenv("FRONTEND_URL", "http://localhost:5173")

    @property
    def CORS_ORIGINS(self) -> list:
        return [o.strip() for o in self.FRONTEND_URL.split(",") if o.strip()]

    # Uploads
    UPLOAD_DIR: Path = BASE_DIR / os.getenv("UPLOAD_DIR", "uploads")
    MAX_FILE_SIZE_MB: int = _int(os.getenv("MAX_FILE_SIZE_MB"), 15)

    # ML
    EMBEDDING_MODEL: str = os.getenv("EMBEDDING_MODEL", "all-MiniLM-L6-v2")
    MODEL_CACHE_DIR: Path = BASE_DIR / os.getenv("TRANSFORMERS_CACHE", "models_dir")

    # Hybrid matching weights
    MATCH_SEMANTIC_WEIGHT: float = _float(os.getenv("MATCH_SEMANTIC_WEIGHT"), 0.40)
    MATCH_SKILL_WEIGHT: float = _float(os.getenv("MATCH_SKILL_WEIGHT"), 0.30)
    MATCH_EXPERIENCE_WEIGHT: float = _float(os.getenv("MATCH_EXPERIENCE_WEIGHT"), 0.15)
    MATCH_EDUCATION_WEIGHT: float = _float(os.getenv("MATCH_EDUCATION_WEIGHT"), 0.10)
    MATCH_PROJECT_WEIGHT: float = _float(os.getenv("MATCH_PROJECT_WEIGHT"), 0.05)

    # Recommendation thresholds
    THRESHOLD_STRONGLY_RECOMMEND: float = _float(os.getenv("THRESHOLD_STRONGLY_RECOMMEND"), 90)
    THRESHOLD_RECOMMEND: float = _float(os.getenv("THRESHOLD_RECOMMEND"), 80)
    THRESHOLD_REVIEW: float = _float(os.getenv("THRESHOLD_REVIEW"), 70)

    # AI provider (optional)
    AI_API_KEY: str = os.getenv("AI_API_KEY", "")
    AI_BASE_URL: str = os.getenv("AI_BASE_URL", "")
    AI_MODEL: str = os.getenv("AI_MODEL", "")
    AI_TIMEOUT_SECONDS: int = _int(os.getenv("AI_TIMEOUT_SECONDS"), 30)

    # Seed demo recruiter on startup (dev convenience; matches frontend demo login)
    SEED_DEMO_DATA: bool = _bool(os.getenv("SEED_DEMO_DATA"), True)
    DEMO_EMAIL: str = "alexandra.vance@resumeiq.ai"
    DEMO_PASSWORD: str = "DemoPass2026!"


settings = Settings()
