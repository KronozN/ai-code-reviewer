"""
Authentication utilities: password hashing and JWT tokens

Passwords: Argon2id via pwdlib (FastAPI's recommended setup, OWASP's first
choice). Hashes made by the earlier PBKDF2 scheme ("pbkdf2$salt$digest")
still verify and are upgraded to Argon2id on the user's next login.
"""

import hashlib
import hmac
from datetime import datetime, timedelta, timezone
from typing import Optional, Tuple

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from pwdlib import PasswordHash
from pwdlib.hashers.argon2 import Argon2Hasher
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import get_db
from app.models.user import User

ALGORITHM = settings.ALGORITHM
ACCESS_TOKEN_EXPIRE_MINUTES = settings.ACCESS_TOKEN_EXPIRE_MINUTES

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login")

password_hash = PasswordHash((Argon2Hasher(),))

# Verified against when the user doesn't exist, so a login for an unknown
# account costs the same time as one for a real account (no enumeration).
_DUMMY_HASH = password_hash.hash("dummy-password-for-timing-equalisation")

_LEGACY_PREFIX = "pbkdf2$"
_LEGACY_ITERATIONS = 100_000


def hash_password(password: str) -> str:
    """Hash a password with Argon2id"""
    return password_hash.hash(password)


def _verify_legacy_pbkdf2(password: str, hashed: str) -> bool:
    try:
        _, salt, digest = hashed.split("$", 2)
    except ValueError:
        return False
    candidate = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), salt.encode("utf-8"), _LEGACY_ITERATIONS
    ).hex()
    return hmac.compare_digest(candidate, digest)


def verify_and_update_password(password: str, hashed: Optional[str]) -> Tuple[bool, Optional[str]]:
    """
    Verify a password. Returns (valid, new_hash); new_hash is set when the stored
    hash uses an old scheme or outdated parameters and should be replaced.
    """
    if not hashed:
        password_hash.verify(password, _DUMMY_HASH)
        return False, None
    if hashed.startswith(_LEGACY_PREFIX):
        if _verify_legacy_pbkdf2(password, hashed):
            return True, hash_password(password)
        return False, None
    try:
        return password_hash.verify_and_update(password, hashed)
    except Exception:
        return False, None


def verify_password(password: str, hashed: str) -> bool:
    """Verify a password against its hash"""
    return verify_and_update_password(password, hashed)[0]


def token_claims(user: User) -> dict:
    """Claims identifying a user in an access token: subject and revocation version."""
    return {"sub": str(user.id), "ver": user.token_version or 0}


def create_access_token(data: dict, expires_delta: Optional[timedelta] = None) -> str:
    """Create a JWT access token"""
    now = datetime.now(timezone.utc)
    to_encode = data.copy()
    to_encode.update({
        "iat": now,
        "exp": now + (expires_delta or timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)),
    })
    return jwt.encode(to_encode, settings.SECRET_KEY, algorithm=ALGORITHM)


async def get_current_user(
    token: str = Depends(oauth2_scheme),
    db: AsyncSession = Depends(get_db),
) -> User:
    """Dependency that resolves the bearer token to a User"""
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(
            token,
            settings.SECRET_KEY,
            algorithms=[ALGORITHM],  # pinned: rejects "none" and algorithm swaps
            options={"require": ["exp", "sub"]},
        )
        user_id = int(payload["sub"])
        # Tokens issued before versioning carry no "ver": treat as version 0
        token_version = int(payload.get("ver", 0))
    except (jwt.InvalidTokenError, KeyError, TypeError, ValueError):
        raise credentials_exception

    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if user is None or not user.is_active:
        raise credentials_exception
    # SECURITY: revoked by /auth/logout-all (or any future password change)
    if token_version != (user.token_version or 0):
        raise credentials_exception
    return user
