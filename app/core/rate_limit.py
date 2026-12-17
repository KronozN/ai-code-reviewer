"""
Fixed-window rate limiting as FastAPI dependencies.

Uses an atomic Redis INCR + EXPIRE when Redis is up; otherwise a
per-process counter (fine for a single worker, approximate across several).
"""

import time
from typing import Callable, Dict, Tuple

from fastapi import HTTPException, Request, status

from app.core import redis as redis_mod
from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)

_WINDOW_SECONDS = 60
_memory_counters: Dict[str, Tuple[int, float]] = {}
_MEMORY_MAX_KEYS = 10_000


def reset_memory_counters() -> None:
    _memory_counters.clear()


def client_ip(request: Request) -> str:
    # Uses the socket peer. Behind a reverse proxy, run uvicorn with
    # --proxy-headers --forwarded-allow-ips=<proxy> so this is the real client.
    return request.client.host if request.client else "unknown"


async def _hit(key: str, limit: int) -> Tuple[bool, int]:
    """Count one request; return (allowed, seconds until the window resets)."""
    client = redis_mod.redis_client
    if client is not None:
        try:
            async with client.pipeline(transaction=True) as pipe:
                pipe.incr(key)
                pipe.expire(key, _WINDOW_SECONDS, nx=True)
                pipe.ttl(key)
                count, _, ttl = await pipe.execute()
            return count <= limit, max(int(ttl), 1)
        except Exception as e:
            logger.warning(f"Rate limit via Redis failed, using memory: {e}")

    now = time.monotonic()
    count, window_end = _memory_counters.get(key, (0, now + _WINDOW_SECONDS))
    if window_end <= now:
        count, window_end = 0, now + _WINDOW_SECONDS
    count += 1
    if len(_memory_counters) >= _MEMORY_MAX_KEYS and key not in _memory_counters:
        # Drop expired windows; if still full, start over rather than grow forever
        for k in [k for k, (_, end) in _memory_counters.items() if end <= now]:
            del _memory_counters[k]
        if len(_memory_counters) >= _MEMORY_MAX_KEYS:
            _memory_counters.clear()
    _memory_counters[key] = (count, window_end)
    return count <= limit, max(int(window_end - now), 1)


async def enforce(scope: str, identity: str, limit: int) -> None:
    if not settings.RATE_LIMIT_ENABLED or limit <= 0:
        return
    allowed, retry_after = await _hit(f"acr:rl:{scope}:{identity}", limit)
    if not allowed:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many requests, please slow down",
            headers={"Retry-After": str(retry_after)},
        )


def limit_by_ip(scope: str, limit_setting: str) -> Callable:
    """Dependency: limit requests per client IP. The limit is read per request."""
    async def dependency(request: Request) -> None:
        await enforce(scope, client_ip(request), getattr(settings, limit_setting))
    return dependency
