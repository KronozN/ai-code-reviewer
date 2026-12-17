"""
Error handling, request tracing, log redaction and auth hardening
(see SECURITY_AUDIT.md).
"""

import logging
import uuid

import pytest


async def _register(client, **over):
    u = f"h_{uuid.uuid4().hex[:8]}"
    body = {"email": f"{u}@Example.COM", "username": u, "password": "password123", **over}
    return await client.post("/api/v1/auth/register", json=body), body


# --- consistent errors + request id ------------------------------------------------

async def test_every_response_has_a_request_id(client):
    res = await client.get("/health")
    assert len(res.headers["x-request-id"]) == 32


async def test_valid_incoming_request_id_is_kept_and_unsafe_one_replaced(client):
    res = await client.get("/health", headers={"X-Request-ID": "trace-abc-12345"})
    assert res.headers["x-request-id"] == "trace-abc-12345"
    res = await client.get("/health", headers={"X-Request-ID": "bad\r\nSet-Cookie: x"})
    assert res.headers["x-request-id"] != "bad\r\nSet-Cookie: x"


async def test_http_errors_use_the_envelope(client):
    res = await client.get("/api/v1/reviews/1")  # no token
    body = res.json()
    assert res.status_code == 401
    assert body["error"]["code"] == "unauthorized"
    assert body["error"]["request_id"] == res.headers["x-request-id"]
    assert body["detail"]  # backwards compatible


async def test_validation_errors_never_echo_submitted_values(client, caplog):
    secret = "Sup3rSecretButShort"[:7]  # too short -> rejected by validation
    with caplog.at_level(logging.DEBUG):
        res = await client.post("/api/v1/auth/register", json={
            "email": "v@example.com", "username": "valid_name", "password": secret})
    assert res.status_code == 422
    assert secret not in res.text
    assert all("input" not in e and "ctx" not in e for e in res.json()["detail"])
    assert res.json()["error"]["code"] == "validation_error"
    assert secret not in caplog.text  # nor in the logs


async def test_unhandled_errors_hide_internals(client, monkeypatch):
    from app.core.ai_engine import ai_engine

    async def boom(*a, **k):
        raise RuntimeError("db password=hunter2 at /srv/app/secret.py")

    monkeypatch.setattr(ai_engine, "suggest_api_versions", boom)
    monkeypatch.setattr("app.api.v1.api._cached_analysis", boom)
    from httpx import ASGITransport, AsyncClient

    from app.main import app

    res, body = await _register(client)
    token = res.json()["access_token"]
    # A real HTTP client sees the response; the test transport would re-raise by default
    async with AsyncClient(transport=ASGITransport(app=app, raise_app_exceptions=False),
                           base_url="http://test") as raw:
        res = await raw.post("/api/v1/review", headers={"Authorization": f"Bearer {token}"},
                             json={"project_name": "p", "language": "python", "code_content": "x = 1"})
    assert res.status_code == 500
    assert "hunter2" not in res.text and "secret.py" not in res.text and "Traceback" not in res.text
    assert res.json()["error"] == {
        "code": "internal_error", "message": "Internal server error",
        "request_id": res.headers["x-request-id"]}


# --- log redaction -----------------------------------------------------------------

@pytest.mark.parametrize("raw,leak", [
    ("Authorization: Bearer abc.def.ghi", "abc.def.ghi"),
    ('{"password": "hunter2"}', "hunter2"),
    ("password=hunter2&next=/", "hunter2"),
    ("postgresql://user:pw123@db:5432/app", "pw123"),
    ("token eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxIn0.c2lnbmF0dXJlMTIz", "eyJzdWIiOiIxIn0"),
])
def test_redact_scrubs_secrets(raw, leak):
    from app.core.logging import redact

    assert leak not in redact(raw)


def test_redacting_filter_scrubs_messages_and_tracebacks():
    from app.core.logging import RedactingFilter

    try:
        raise ValueError("password=hunter2")
    except ValueError:
        import sys
        record = logging.LogRecord("t", logging.ERROR, __file__, 1, "token=%s", ("abc123",), sys.exc_info())
    assert RedactingFilter().filter(record)
    assert "abc123" not in record.getMessage()
    assert "hunter2" not in record.exc_text
    assert record.request_id == "-"


# --- auth --------------------------------------------------------------------------

async def test_email_login_is_case_insensitive(client):
    res, body = await _register(client)
    assert res.status_code == 201
    assert res.json()["user"]["email"] == body["email"].lower()
    for ident in (body["email"], body["email"].upper(), body["email"].lower()):
        login = await client.post("/api/v1/auth/login", data={"username": ident, "password": "password123"})
        assert login.status_code == 200, ident


async def test_duplicate_email_detected_regardless_of_case(client):
    res, body = await _register(client)
    again = await client.post("/api/v1/auth/register", json={
        "email": body["email"].swapcase(), "username": f"x_{uuid.uuid4().hex[:6]}", "password": "password123"})
    assert again.status_code == 400


def test_production_refuses_wildcard_hosts(monkeypatch):
    from pydantic import ValidationError

    from app.core.config import Settings

    monkeypatch.setenv("ENVIRONMENT", "production")
    monkeypatch.setenv("SECRET_KEY", "k" * 48)
    monkeypatch.setenv("ALLOWED_HOSTS", "*")
    with pytest.raises(ValidationError, match="ALLOWED_HOSTS"):
        Settings(_env_file=None)


# --- CORS on unhandled 5xx (audit 3.5) -----------------------------------------------

async def test_unhandled_errors_carry_cors_only_for_allowed_origins(client, monkeypatch):
    from httpx import ASGITransport, AsyncClient

    from app.core.config import settings
    from app.main import app

    async def boom(*a, **k):
        raise RuntimeError("boom")

    monkeypatch.setattr("app.api.v1.api._cached_analysis", boom)
    res, _ = await _register(client)
    auth = {"Authorization": f"Bearer {res.json()['access_token']}"}
    body = {"project_name": "p", "language": "python", "code_content": "x = 1"}
    allowed = settings.ALLOWED_ORIGINS[0]
    async with AsyncClient(transport=ASGITransport(app=app, raise_app_exceptions=False),
                           base_url="http://test") as raw:
        ok = await raw.post("/api/v1/review", headers={**auth, "Origin": allowed}, json=body)
        evil = await raw.post("/api/v1/review", headers={**auth, "Origin": "https://evil.example"}, json=body)
    assert ok.status_code == 500 and ok.headers["access-control-allow-origin"] == allowed
    assert evil.status_code == 500 and "access-control-allow-origin" not in evil.headers


# --- token revocation (audit 3.2) ----------------------------------------------------

async def test_logout_all_revokes_every_existing_token(client):
    res, body = await _register(client)
    first = {"Authorization": f"Bearer {res.json()['access_token']}"}
    login = await client.post("/api/v1/auth/login",
                              data={"username": body["username"], "password": body["password"]})
    second = {"Authorization": f"Bearer {login.json()['access_token']}"}
    assert (await client.get("/api/v1/reviews", headers=first)).status_code == 200

    assert (await client.post("/api/v1/auth/logout-all", headers=first)).status_code == 204
    assert (await client.get("/api/v1/reviews", headers=first)).status_code == 401
    assert (await client.get("/api/v1/reviews", headers=second)).status_code == 401

    fresh = await client.post("/api/v1/auth/login",
                              data={"username": body["username"], "password": body["password"]})
    assert (await client.get("/api/v1/reviews",
                             headers={"Authorization": f"Bearer {fresh.json()['access_token']}"})).status_code == 200


async def test_logout_all_requires_authentication(client):
    assert (await client.post("/api/v1/auth/logout-all")).status_code == 401


async def test_tokens_without_version_claim_still_work_until_revoked(client):
    from app.core.auth import create_access_token

    res, _ = await _register(client)
    uid = res.json()["user"]["id"]
    legacy = {"Authorization": f"Bearer {create_access_token({'sub': str(uid)})}"}
    assert (await client.get("/api/v1/reviews", headers=legacy)).status_code == 200
    await client.post("/api/v1/auth/logout-all", headers=legacy)
    assert (await client.get("/api/v1/reviews", headers=legacy)).status_code == 401
