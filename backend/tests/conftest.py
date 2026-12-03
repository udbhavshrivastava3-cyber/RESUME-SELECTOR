"""Pytest fixtures: isolated test database + authenticated API client.

Uses a dedicated `resumeiq_test` MongoDB database (dropped before/after the
session) so local dev data in `resumeiq` is never touched. The TestClient
lifespan loads the embedding model ONCE for the whole session (like prod).
"""
import os

# Must be set BEFORE any app module imports settings.
os.environ["DATABASE_NAME"] = "resumeiq_test"
os.environ["SEED_DEMO_DATA"] = "true"
# Keep tests hermetic: never call the real LLM provider even when .env has a key.
os.environ["AI_API_KEY"] = ""

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from pymongo import MongoClient  # noqa: E402

from app.config.settings import settings  # noqa: E402
from app.main import app  # noqa: E402

TEST_DB = "resumeiq_test"


@pytest.fixture(scope="session")
def client():
    # Standalone cleanup client (survives the app's lifespan shutdown).
    cleanup = MongoClient(settings.MONGODB_URI, serverSelectionTimeoutMS=5000)
    cleanup.drop_database(TEST_DB)  # clean start

    with TestClient(app) as c:
        yield c

    cleanup.drop_database(TEST_DB)
    cleanup.close()


@pytest.fixture(scope="session")
def auth_headers(client):
    """Register a fresh test user and return bearer auth headers."""
    import uuid

    email = f"recruiter-{uuid.uuid4().hex[:8]}@testmail.dev"
    resp = client.post("/api/auth/register", json={
        "name": "Test Recruiter",
        "email": email,
        "company": "TestCorp",
        "password": "SuperSecret123",
    })
    assert resp.status_code == 200, resp.text
    token = resp.json()["data"]["token"]
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture(scope="session")
def second_user_headers(client):
    """A second account for authorization (ownership) tests."""
    import uuid

    email = f"other-{uuid.uuid4().hex[:8]}@testmail.dev"
    resp = client.post("/api/auth/register", json={
        "name": "Other Recruiter",
        "email": email,
        "company": "OtherCorp",
        "password": "OtherSecret123",
    })
    token = resp.json()["data"]["token"]
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture()
def anon_client(client):
    """Client with cookies cleared (register/login set an auth cookie)."""
    client.cookies.clear()
    return client
