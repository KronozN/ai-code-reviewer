"""
JSON cache: Redis when available, bounded in-process TTL/LRU otherwise.

Redis is optional in this app, so every helper here degrades to a
per-process store instead of failing. The in-process store is bounded
(LRU eviction) so it cannot grow without limit.
"""

import hashlib
import json
import time
from collections import OrderedDict
from typing import Any, Optional

from app.core import redis as redis_mod
from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)


class _MemoryTTLCache:
    def __init__(self, max_items: int):
        self.max_items = max_items
        self._data: "OrderedDict[str, tuple[float, str]]" = OrderedDict()

    def get(self, key: str) -> Optional[str]:
        item = self._data.get(key)
        if item is None:
            return None
        expires_at, value = item
        if expires_at < time.monotonic():
            self._data.pop(key, None)
            return None
        self._data.move_to_end(key)
        return value

    def set(self, key: str, value: str, ttl: int) -> None:
        self._data[key] = (time.monotonic() + ttl, value)
        self._data.move_to_end(key)
        while len(self._data) > self.max_items:
            self._data.popitem(last=False)

    def clear(self) -> None:
        self._data.clear()


memory_cache = _MemoryTTLCache(settings.REVIEW_CACHE_MAX_ITEMS)


def make_key(namespace: str, *parts: str) -> str:
    """Stable, fixed-length key; raw user input never appears in a cache key."""
    digest = hashlib.sha256("\x1f".join(parts).encode("utf-8")).hexdigest()
    return f"acr:{namespace}:{digest}"


async def get_json(key: str) -> Optional[Any]:
    raw: Optional[str] = None
    client = redis_mod.redis_client
    if client is not None:
        try:
            raw = await client.get(key)
        except Exception as e:  # Redis went away: fall through to memory
            logger.warning(f"Cache read failed, using memory cache: {e}")
    if raw is None:
        raw = memory_cache.get(key)
    if raw is None:
        return None
    try:
        return json.loads(raw)
    except ValueError:
        return None


async def set_json(key: str, value: Any, ttl: int) -> None:
    raw = json.dumps(value, default=str)
    client = redis_mod.redis_client
    if client is not None:
        try:
            await client.set(key, raw, ex=ttl)
            return
        except Exception as e:
            logger.warning(f"Cache write failed, using memory cache: {e}")
    memory_cache.set(key, raw, ttl)
