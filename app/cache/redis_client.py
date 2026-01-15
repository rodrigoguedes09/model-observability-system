"""Redis cache client for statistics and metrics."""

from typing import Any, Optional
import json
import redis.asyncio as redis
from app.config import settings


class RedisClient:
    """Redis client for caching and real-time statistics."""

    def __init__(self):
        self.redis: Optional[redis.Redis] = None

    async def connect(self):
        """Establish Redis connection."""
        self.redis = await redis.from_url(
            str(settings.redis_url),
            max_connections=settings.redis_max_connections,
            encoding="utf-8",
            decode_responses=True,
        )

    async def disconnect(self):
        """Close Redis connection."""
        if self.redis:
            await self.redis.close()

    async def get(self, key: str) -> Optional[Any]:
        """Get value from cache."""
        if not self.redis:
            return None
        value = await self.redis.get(key)
        if value:
            try:
                return json.loads(value)
            except json.JSONDecodeError:
                return value
        return None

    async def set(
        self, key: str, value: Any, ttl: Optional[int] = None
    ) -> bool:
        """Set value in cache with optional TTL."""
        if not self.redis:
            return False
        try:
            serialized = json.dumps(value) if not isinstance(value, str) else value
            if ttl:
                await self.redis.setex(key, ttl, serialized)
            else:
                await self.redis.set(key, serialized)
            return True
        except Exception as e:
            print(f"Redis set error: {e}")
            return False

    async def delete(self, key: str) -> bool:
        """Delete key from cache."""
        if not self.redis:
            return False
        await self.redis.delete(key)
        return True

    async def increment(self, key: str, amount: int = 1) -> int:
        """Increment counter."""
        if not self.redis:
            return 0
        return await self.redis.incrby(key, amount)

    async def get_pattern(self, pattern: str) -> list[str]:
        """Get all keys matching pattern."""
        if not self.redis:
            return []
        return await self.redis.keys(pattern)

    async def delete_pattern(self, pattern: str) -> int:
        """Delete all keys matching pattern."""
        if not self.redis:
            return 0
        keys = await self.get_pattern(pattern)
        if keys:
            return await self.redis.delete(*keys)
        return 0

    async def ping(self) -> bool:
        """Check Redis connectivity."""
        if not self.redis:
            return False
        try:
            await self.redis.ping()
            return True
        except Exception:
            return False


# Global Redis client instance
redis_client = RedisClient()
