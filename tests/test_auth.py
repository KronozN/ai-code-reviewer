"""	egration tests for authentication endpoints
"""

import uuid

import pytest


def _unique_user():
    uname = f"user_{uuid.uuid4().hex[:8]}"
    return {
        "email": f"{uname}@example.com",
        "username": uname,
        "password": "password123",
    }


async def test_register_returns_token(client):
    payload = _unique_user()
    res = await client.post("/api/v1/auth/register", json=payload)
    assert res.status_code == 201
    body = res.json()
    assert body["access_token"]
    assert body["user"]["username"] == payload["username"]


async def test_register_duplicate_email_rejected(client):
    payload = _unique_user()
    await client.post("/api/v1/auth/register", json=payload)
    res = await client.post("/api/v1/auth/register", json=payload)
    assert res.status_code == 400


async def test_login_success(client):
    payload = _unique_user()
    await client.post("/api/v1/auth/register", json=payload)
    res = await client.post(
        "/api/v1/auth/login",
        data={"username": payload["email"], "password": payload["password"]},
    )
    assert res.status_code == 200
    assert res.json()["access_token"]


async def test_login_wrong_password(client):
    payload = _unique_user()
    await client.post("/api/v1/auth/register", json=payload)
    res = await client.post(
        "/api/v1/auth/login",
        data={"username": payload["username"], "password": "wrong-password"},
    )
    assert res.status_code == 401


async def test_protected_route_requires_token(client):
    res = await client.post(
        "/api/v1/review",
        json={
            "project_name": "x",
            "language": "python",
            "code_content": "print(1)",
        },
    )
    assert res.status_code == 401


async def test_invalid_token_rejected(client):
    res = await client.get(
        "/api/v1/reviews",
        headers={"Authorization": "Bearer not-a-real-token"},
    )
    assert res.status_code == 401
