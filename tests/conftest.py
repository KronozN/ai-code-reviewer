"""
Pytest fixtures: isolated SQLite DB and authenticated API client
"""

import os
import uuid

# Must be set before app modules are imported (engine is created at import time)
os.environ.setdefault("DATABASE_URL", "sqlite+aiosqlite:///./test_acr.db")
os.environ.setdefault("SECRET_KEY", "test-secret-key-for-pytest-at-least-32-bytes")
os.environ.setdefault("ENVIRONMENT", "test")
# Generous limits so the suite isn't throttled; rate-limit tests lower them explicitly
os.environ.setdefault("RATE_LIMIT_AUTH_PER_MINUTE", "1000")
os.environ.setdefault("RATE_LIMIT_REVIEW_PER_MINUTE", "1000")
os.environ.setdefault("RATE_LIMIT_SUGGEST_PER_MINUTE", "1000")

import pytest_asyncio
from httpx import ASGITransport, AsyncClient

TEST_DB = "test_acr.db"


@pytest_asyncio.fixture
async def client():
    """HTTP client bound to the FastAPI app with a fresh schema"""
    from app.core.cache import memory_cache
    from app.core.database import engine, init_db
    from app.core.rate_limit import reset_memory_counters
    from app.main import app

    # Isolate tests: no cached analyses or rate-limit counts carried over
    memory_cache.clear()
    reset_memory_counters()

    # SQLAlchemy 2.1 pools aiosqlite file connections: close them before
    # deleting the file, or they keep writing to the unlinked (read-only) inode.
    await engine.dispose()
    if os.path.exists(TEST_DB):
        os.remove(TEST_DB)

    await init_db()
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as c:
        yield c


@pytest_asyncio.fixture
async def auth_headers(client):
    """Register a fresh user and return Authorization headers"""
    uname = f"user_{uuid.uuid4().hex[:8]}"
    reg = await client.post(
        "/api/v1/auth/register",
        json={
            "email": f"{uname}@example.com",
            "username": uname,
            "password": "password123",
        },
    )
    assert reg.status_code == 201

    login = await client.post(
        "/api/v1/auth/login",
        data={"username": uname, "password": "password123"},
    )
    assert login.status_code == 200
    token = login.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}
