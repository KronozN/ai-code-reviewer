"""
Redis connection and utilities
"""

import redis.asyncio as redis
from typing import Optional, Any
from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)

# Global Redis client
redis_client: Optional[redis.Redis] = None


async def init_redis() -> None:
    """Initialize Redis connection"""
    global redis_client
    try:
        redis_client = redis.from_url(
            settings.REDIS_URL,
            encoding="utf-8",
            decode_responses=True,
            max_connections=settings.REDIS_POOL_SIZE
        )
        
        # Test connection
        await redis_client.ping()
        logger.info("Redis connection established successfully")
    except Exception as e:
        logger.warning(f"Redis unavailable, continuing without cache: {e}")
        redis_client = None


async def get_redis() -> redis.Redis:
    """Get Redis client instance"""
    if redis_client is None:
        raise RuntimeError("Redis not initialized")
    return redis_client


async def close_redis() -> None:
    """Close Redis connection"""
    global redis_client
    if redis_client:
        await redis_client.close()
        redis_client = None
        logger.info("Redis connection closed")


# Cache utilities
async def set_cache(key: str, value: Any, expire: int = 3600) -> bool:
    """Set a value in cache with expiration"""
    try:
        redis_client = await get_redis()
        await redis_client.set(key, str(value), ex=expire)
        return True
    except Exception as e:
        logger.error(f"Failed to set cache: {e}")
        return False


async def get_cache(key: str) -> Optional[str]:
    """Get a value from cache"""
    try:
        redis_client = await get_redis()
        return await redis_client.get(key)
    except Exception as e:
        logger.error(f"Failed to get cache: {e}")
        return None


async def delete_cache(key: str) -> bool:
    """Delete a key from cache"""
    try:
        redis_client = await get_redis()
        await redis_client.delete(key)
        return True
    except Exception as e:
        logger.error(f"Failed to delete cache: {e}")
        return False


async def clear_cache_pattern(pattern: str) -> bool:
    """Clear cache keys matching a pattern"""
    try:
        redis_client = await get_redis()
        keys = await redis_client.keys(pattern)
        if keys:
            await redis_client.delete(*keys)
        return True
    except Exception as e:
        logger.error(f"Failed to clear cache pattern: {e}")
        return False


# Rate limiting utilities
async def check_rate_limit(key: str, limit: int, window: int) -> bool:
    """Check if rate limit is exceeded"""
    try:
        redis_client = await get_redis()
        current = await redis_client.get(key)
        
        if current is None:
            await redis_client.setex(key, window, 1)
            return True
        
        count = int(current)
        if count >= limit:
            return False
        
        await redis_client.incr(key)
        return True
    except Exception as e:
        logger.error(f"Rate limit check failed: {e}")
        return True  # Allow on error


async def get_rate_limit_info(key: str) -> dict:
    """Get rate limit information for a key"""
    try:
        redis_client = await get_redis()
        current = await redis_client.get(key)
        ttl = await redis_client.ttl(key)
        
        return {
            "current": int(current) if current else 0,
            "ttl": ttl if ttl > 0 else 0
        }
    except Exception as e:
        logger.error(f"Failed to get rate limit info: {e}")
        return {"current": 0, "ttl": 0}
