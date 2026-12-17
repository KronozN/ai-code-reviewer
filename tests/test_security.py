"""
Security, validation, caching and rate-limit tests.

Each test pins down one hardening change; the LLM engine is mocked.
"""

import asyncio
import uuid
from datetime import timedelta

import jwt
import pytest

from app.core.config import settings

ANALYSIS = {
    "score": 77,
    "issues": ["Hard-coded secret"],
    "suggestions": ["Load secrets from the environment"],
    "human_review_required": False,
    "priority": "medium",
    "source": "model",
}


@pytest.fixture
def analyze_calls(monkeypatch):
    """Mock the model and count how many times it actually runs."""
    from app.core.ai_engine import ai_engine

    calls = []

    async def fake_analyze(code_content, language, project_context=""):
        calls.append(code_content)
        return dict(ANALYSIS)

    monkeypatch.setattr(ai_engine, "analyze_code", fake_analyze)
    return calls


async def _register(client, **overrides):
    uname = f"u_{uuid.uuid4().hex[:8]}"
    body = {"email": f"{uname}@example.com", "username": uname, "password": "password123"}
    body.update(overrides)
    res = await client.post("/api/v1/auth/register", json=body)
    return res, uname


async def _auth(client):
    res, _ = await _register(client)
    assert res.status_code == 201, res.text
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def _review(**overrides):
    body = {"project_name": "p", "language": "python", "code_content": "x = 1"}
    body.update(overrides)
    return body


# --- Authorization -----------------------------------------------------------

async def test_cannot_read_another_users_review(client, analyze_calls):
    alice, bob = await _auth(client), await _auth(client)
    created = await client.post("/api/v1/review", json=_review(), headers=alice)
    review_id = created.json()["review_id"]

    assert (await client.get(f"/api/v1/reviews/{review_id}", headers=alice)).status_code == 200
    res = await client.get(f"/api/v1/reviews/{review_id}", headers=bob)
    assert res.status_code == 404  # same answer as a missing review: no ID probing


async def test_register_cannot_choose_role(client):
    res, _ = await _register(client, role="admin")
    assert res.status_code == 422  # unknown field rejected, not silently honoured


async def test_registered_user_is_developer(client):
    res, _ = await _register(client)
    assert res.json()["user"]["role"] == "developer"


# --- Tokens ------------------------------------------------------------------

async def test_token_signed_with_other_key_rejected(client):
    forged = jwt.encode({"sub": "1", "exp": 9999999999}, "attacker-key-" + "x" * 32, algorithm="HS256")
    res = await client.get("/api/v1/reviews", headers={"Authorization": f"Bearer {forged}"})
    assert res.status_code == 401


async def test_unsigned_none_alg_token_rejected(client):
    forged = jwt.encode({"sub": "1", "exp": 9999999999}, None, algorithm="none")
    res = await client.get("/api/v1/reviews", headers={"Authorization": f"Bearer {forged}"})
    assert res.status_code == 401


async def test_expired_token_rejected(client):
    from app.core.auth import create_access_token

    token = create_access_token({"sub": "1"}, expires_delta=timedelta(seconds=-1))
    res = await client.get("/api/v1/reviews", headers={"Authorization": f"Bearer {token}"})
    assert res.status_code == 401


async def test_non_numeric_subject_is_401_not_500(client):
    token = jwt.encode({"sub": "abc", "exp": 9999999999}, settings.SECRET_KEY, algorithm=settings.ALGORITHM)
    res = await client.get("/api/v1/reviews", headers={"Authorization": f"Bearer {token}"})
    assert res.status_code == 401


# --- Passwords -----------------------------------------------------------------

def test_new_hashes_are_argon2id():
    from app.core.auth import hash_password

    assert hash_password("password123").startswith("$argon2id$")


async def test_legacy_pbkdf2_hash_still_logs_in_and_is_upgraded(client):
    import hashlib
    from sqlalchemy import select

    from app.core.database import AsyncSessionLocal
    from app.models.user import User

    res, uname = await _register(client)
    salt = "a" * 32
    digest = hashlib.pbkdf2_hmac("sha256", b"password123", salt.encode(), 100_000).hex()
    async with AsyncSessionLocal() as db:
        user = (await db.execute(select(User).where(User.username == uname))).scalar_one()
        user.hashed_password = f"pbkdf2${salt}${digest}"
        await db.commit()

    login = await client.post("/api/v1/auth/login", data={"username": uname, "password": "password123"})
    assert login.status_code == 200

    async with AsyncSessionLocal() as db:
        user = (await db.execute(select(User).where(User.username == uname))).scalar_one()
        assert user.hashed_password.startswith("$argon2id$")


async def test_overlong_password_rejected_at_registration(client):
    res, _ = await _register(client, password="x" * 129)
    assert res.status_code == 422


# --- Input validation -------------------------------------------------------------

@pytest.mark.parametrize("override", [
    {"language": "cobol"},                                   # unsupported language
    {"code_content": ""},                                    # empty
    {"code_content": "   \n  "},                             # blank
    {"code_content": "x" * (settings.MAX_CODE_CHARS + 1)},   # too long
    {"code_content": "a\x00b"},                              # NUL byte
    {"project_name": "x" * 256},                             # longer than DB column
    {"project_name": "bad\nname"},                           # control character
    {"file_path": "x" * 501},
    {"priority_score": 101},
    {"user_id": 1},                                          # mass-assignment attempt
])
async def test_review_input_validation(client, analyze_calls, override):
    headers = await _auth(client)
    res = await client.post("/api/v1/review", json=_review(**override), headers=headers)
    assert res.status_code == 422
    assert analyze_calls == []  # rejected before reaching the model


async def test_language_is_normalised(client, analyze_calls):
    headers = await _auth(client)
    res = await client.post("/api/v1/review", json=_review(language="  Python "), headers=headers)
    assert res.status_code == 200


@pytest.mark.parametrize("username", ["ab", "bad name", "x" * 51, "semi;colon"])
async def test_username_validation(client, username):
    res, _ = await _register(client, username=username)
    assert res.status_code == 422


async def test_oversized_body_rejected_before_parsing(client):
    big = "x" * (settings.MAX_REQUEST_BYTES + 1)
    res = await client.post("/api/v1/suggest", content=big, headers={"Content-Type": "application/json"})
    assert res.status_code == 413


# --- Caching ---------------------------------------------------------------------

async def test_identical_review_served_from_cache(client, analyze_calls):
    headers = await _auth(client)
    first = await client.post("/api/v1/review", json=_review(code_content="y = 2"), headers=headers)
    second = await client.post("/api/v1/review", json=_review(code_content="y = 2"), headers=headers)
    assert first.json()["cached"] is False
    assert second.json()["cached"] is True
    assert len(analyze_calls) == 1                         # model ran once
    assert second.json()["review_id"] != first.json()["review_id"]  # still stored per submission


async def test_fallback_analysis_is_not_cached(client, monkeypatch):
    from app.core.ai_engine import ai_engine

    calls = []

    async def failing_analyze(code_content, language, project_context=""):
        calls.append(1)
        return ai_engine._get_fallback_analysis()

    monkeypatch.setattr(ai_engine, "analyze_code", failing_analyze)
    headers = await _auth(client)
    for _ in range(2):
        await client.post("/api/v1/review", json=_review(code_content="z = 3"), headers=headers)
    assert len(calls) == 2  # retried, not stuck on "AI analysis unavailable"


async def test_versions_is_cacheable_and_current(client):
    res = await client.get("/api/v1/versions")
    assert "max-age" in res.headers["cache-control"]
    versions = {v["api_name"]: v for v in res.json()["versions"]}
    assert versions["GitHub REST API"]["latest_version"] == "2026-03-10"
    assert versions["AWS SDK for JavaScript"]["end_of_support"] == "2025-09-08"


# --- Rate limiting ------------------------------------------------------------------

async def test_login_is_rate_limited(client, monkeypatch):
    monkeypatch.setattr(settings, "RATE_LIMIT_AUTH_PER_MINUTE", 3)
    codes = []
    for _ in range(5):
        res = await client.post("/api/v1/auth/login", data={"username": "nobody", "password": "wrong-password"})
        codes.append(res.status_code)
    assert codes[:3] == [401, 401, 401]
    assert codes[3] == 429
    assert "retry-after" in res.headers


async def test_review_is_rate_limited_per_user(client, analyze_calls, monkeypatch):
    headers = await _auth(client)
    monkeypatch.setattr(settings, "RATE_LIMIT_REVIEW_PER_MINUTE", 2)
    codes = [
        (await client.post("/api/v1/review", json=_review(code_content=f"v = {i}"), headers=headers)).status_code
        for i in range(3)
    ]
    assert codes == [200, 200, 429]


# --- Headers, CORS, docs -------------------------------------------------------------

async def test_security_headers_present(client):
    res = await client.get("/health")
    assert res.headers["x-content-type-options"] == "nosniff"
    assert res.headers["x-frame-options"] == "DENY"
    assert "default-src 'none'" in res.headers["content-security-policy"]


async def test_cors_only_allows_configured_origin(client):
    ok = await client.options("/api/v1/versions", headers={
        "Origin": "http://localhost:3000", "Access-Control-Request-Method": "GET"})
    evil = await client.options("/api/v1/versions", headers={
        "Origin": "https://evil.example", "Access-Control-Request-Method": "GET"})
    assert ok.headers.get("access-control-allow-origin") == "http://localhost:3000"
    assert "access-control-allow-origin" not in evil.headers
    assert "access-control-allow-credentials" not in ok.headers


def test_production_refuses_weak_secret_key(monkeypatch):
    from pydantic import ValidationError

    from app.core.config import Settings

    monkeypatch.setenv("ENVIRONMENT", "production")
    monkeypatch.setenv("SECRET_KEY", "your-secret-key-here-change-in-production")
    monkeypatch.setenv("ALLOWED_HOSTS", "api.example.com")
    with pytest.raises(ValidationError, match="SECRET_KEY"):
        Settings(_env_file=None)


def test_docs_disabled_in_production_by_default(monkeypatch):
    from app.core.config import Settings

    monkeypatch.setenv("ENVIRONMENT", "production")
    monkeypatch.setenv("SECRET_KEY", "k" * 48)
    monkeypatch.setenv("ALLOWED_HOSTS", "api.example.com")
    assert Settings(_env_file=None).docs_enabled is False


def test_disallowed_jwt_algorithm_rejected(monkeypatch):
    from pydantic import ValidationError

    from app.core.config import Settings

    monkeypatch.setenv("ALGORITHM", "none")
    with pytest.raises(ValidationError):
        Settings(_env_file=None)


# --- Model output and suggestions ------------------------------------------------------

def test_model_output_is_validated():
    from app.core.ai_engine import ai_engine

    out = ai_engine._normalize_analysis({
        "score": "250",
        "issues": [{"type": "security", "description": "Key in source"}, "y" * 5000],
        "priority": "URGENT",
        "human_review_required": "yes",
    })
    assert out["score"] == 100
    assert out["issues"][0] == "Key in source"          # dicts flattened to readable text
    assert len(out["issues"][1]) == 500                  # bounded length
    assert out["priority"] == "medium"                   # unknown value -> default
    assert out["human_review_required"] is False         # non-bool ignored, derived from score


async def test_suggest_never_builds_links_from_user_input(client):
    code = 'fetch("https://evil.example/\\"><script>");\nfetch("http://api.example.com/users/1")'
    res = await client.post("/api/v1/suggest", json={"code_content": code, "language": "javascript"})
    assert res.status_code == 200
    suggestions = res.json()["suggestions"]
    assert {s["api_name"] for s in suggestions} <= {"evil.example", "api.example.com"}
    assert all(s["documentation_url"] is None for s in suggestions)


async def test_suggest_does_not_load_the_model(client, monkeypatch):
    from app.core.ai_engine import ai_engine

    async def boom():
        raise AssertionError("model must not load for /suggest")

    monkeypatch.setattr(ai_engine, "initialize", boom)
    res = await client.post("/api/v1/suggest", json={"code_content": "requests.get('https://api.github.com')",
                                                     "language": "python"})
    assert res.status_code == 200
    assert res.json()["suggestions"][0]["api_name"] == "api.github.com"


async def test_generation_does_not_block_event_loop(monkeypatch):
    """A slow model call must leave the server free to handle other requests."""
    import time

    from app.core.ai_engine import ai_engine

    monkeypatch.setattr(ai_engine, "_generate_sync", lambda prompt: (time.sleep(0.5), "{}")[1])
    ticks = 0

    async def ticker():
        nonlocal ticks
        while True:
            await asyncio.sleep(0.05)
            ticks += 1

    task = asyncio.create_task(ticker())
    await ai_engine._generate_analysis("prompt")
    task.cancel()
    assert ticks >= 5  # loop kept running during the 0.5 s generation
