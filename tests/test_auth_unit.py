"""
Unit tests for password hashing and JWT helpers
"""

from app.core.auth import (
    create_access_token,
    hash_password,
    verify_password,
)
from jose import jwt
from app.core.config import settings


def test_password_hash_roundtrip():
    hashed = hash_password("super-secret-pw")
    assert hashed != "super-secret-pw"
    assert verify_password("super-secret-pw", hashed)
    assert not verify_password("wrong-pw", hashed)


def test_verify_password_rejects_malformed_hash():
    assert not verify_password("anything", "not-a-valid-hash")


def test_access_token_roundtrip():
    token = create_access_token({"sub": "42"})
    payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
    assert payload["sub"] == "42"
    assert "exp" in payload
