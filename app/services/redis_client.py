"""Redis client with in-memory fallback.

The fallback keeps local development usable when Redis is not installed. In
production, configure REDIS_URL and run Redis for persistence and shared limits.
"""

from __future__ import annotations

import time
from typing import Any

from app.config import REDIS_MAX_CONNECTIONS, REDIS_URL

try:
    import redis
except Exception:  # pragma: no cover - dependency may be absent in old envs
    redis = None


class RedisClient:
    def __init__(self) -> None:
        self._client: Any | None = None
        self._memory: dict[str, tuple[Any, float | None]] = {}
        if redis is not None:
            try:
                pool = redis.ConnectionPool.from_url(
                    REDIS_URL,
                    max_connections=REDIS_MAX_CONNECTIONS,
                    decode_responses=True,
                )
                client = redis.Redis(connection_pool=pool)
                client.ping()
                self._client = client
            except Exception as exc:
                print(f"[Redis] unavailable, using memory fallback: {exc}")

    @property
    def available(self) -> bool:
        return self._client is not None

    def get(self, key: str) -> Any | None:
        if self._client is not None:
            return self._client.get(key)
        item = self._memory.get(key)
        if item is None:
            return None
        value, expires_at = item
        if expires_at is not None and expires_at <= time.time():
            self._memory.pop(key, None)
            return None
        return value

    def set(self, key: str, value: Any, ex: int | None = None) -> None:
        if self._client is not None:
            self._client.set(key, value, ex=ex)
            return
        expires_at = time.time() + ex if ex else None
        self._memory[key] = (value, expires_at)

    def delete(self, key: str) -> None:
        if self._client is not None:
            self._client.delete(key)
            return
        self._memory.pop(key, None)

    def incr(self, key: str, ex: int | None = None) -> int:
        if self._client is not None:
            value = int(self._client.incr(key))
            if value == 1 and ex:
                self._client.expire(key, ex)
            return value
        current = self.get(key)
        value = int(current or 0) + 1
        ttl = ex
        existing = self._memory.get(key)
        if existing and existing[1] is not None:
            ttl = max(1, int(existing[1] - time.time()))
        self.set(key, str(value), ex=ttl)
        return value

    def ping(self) -> bool:
        if self._client is not None:
            try:
                return bool(self._client.ping())
            except Exception:
                return False
        return True


redis_client = RedisClient()
