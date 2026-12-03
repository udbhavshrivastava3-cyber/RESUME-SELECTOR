"""Async MongoDB access (Motor) with index creation."""
from motor.motor_asyncio import AsyncIOMotorClient, AsyncIOMotorDatabase
from pymongo import ASCENDING, TEXT

from app.config.settings import settings


class MongoManager:
    client: AsyncIOMotorClient = None
    db: AsyncIOMotorDatabase = None

    @classmethod
    async def connect(cls) -> AsyncIOMotorDatabase:
        cls.client = AsyncIOMotorClient(
            settings.MONGODB_URI,
            serverSelectionTimeoutMS=5000,
        )
        # Fail fast if unreachable
        await cls.client.admin.command("ping")
        cls.db = cls.client[settings.DATABASE_NAME]
        await cls._ensure_indexes()
        return cls.db

    @classmethod
    async def close(cls) -> None:
        if cls.client:
            cls.client.close()
            cls.client = None
            cls.db = None

    @classmethod
    async def _ensure_indexes(cls) -> None:
        db = cls.db
        await db.users.create_index([("email", ASCENDING)], unique=True)
        await db.jobs.create_index([("status", ASCENDING)])
        await db.jobs.create_index(
            [("title", TEXT), ("department", TEXT), ("location", TEXT)],
            name="job_text_search",
        )
        await db.jobs.create_index([("created_at", ASCENDING)])
        await db.resumes.create_index([("content_hash", ASCENDING)])
        await db.resumes.create_index([("uploaded_at", ASCENDING)])
        await db.candidates.create_index([("job_id", ASCENDING), ("status", ASCENDING)])
        await db.candidates.create_index([("match_score", ASCENDING)])
        await db.screening_results.create_index(
            [("job_id", ASCENDING), ("resume_id", ASCENDING)], unique=True
        )
        await db.screening_results.create_index([("overall_score", ASCENDING)])
        await db.interview_recommendations.create_index(
            [("candidate_id", ASCENDING)], unique=True
        )


def get_db() -> AsyncIOMotorDatabase:
    """FastAPI dependency returning the connected database."""
    if MongoManager.db is None:
        raise RuntimeError("Database not connected")
    return MongoManager.db
