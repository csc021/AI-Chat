"""Redis client with in-memory fallback.

The fallback keeps local development usable when Redis is not installed. In
production, configure REDIS_URL and run Redis for persistence and shared limits.
"""

from __future__ import annotations

import time
from collections import deque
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
        self._streams: dict[str, deque[tuple[str, dict[str, Any]]]] = {}
        self._stream_seq = 0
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

    def xgroup_create(self, stream: str, group: str) -> None:
        if self._client is None:
            self._streams.setdefault(stream, deque())
            return
        try:
            self._client.xgroup_create(stream, group, id="0", mkstream=True)
        except Exception as exc:
            if "BUSYGROUP" not in str(exc):
                raise

    def xadd(self, stream: str, fields: dict[str, Any]) -> str:
        if self._client is not None:
            return str(self._client.xadd(stream, fields))
        self._stream_seq += 1
        entry_id = f"{int(time.time() * 1000)}-{self._stream_seq}"
        self._streams.setdefault(stream, deque()).append((entry_id, fields))
        return entry_id

    def xreadgroup(
        self,
        stream: str,
        group: str,
        consumer: str,
        count: int = 1,
        block_ms: int = 5000,
    ) -> list[tuple[str, dict[str, Any]]]:
        if self._client is not None:
            items = self._client.xreadgroup(
                groupname=group,
                consumername=consumer,
                streams={stream: ">"},
                count=count,
                block=block_ms,
            )
            if not items:
                return []
            return [(entry_id, fields) for _, entries in items for entry_id, fields in entries]

        deadline = time.time() + (block_ms / 1000)
        queue = self._streams.setdefault(stream, deque())
        while time.time() <= deadline:
            if queue:
                return [queue.popleft()]
            time.sleep(0.05)
        return []

    def xack(self, stream: str, group: str, entry_id: str) -> None:
        if self._client is not None:
            self._client.xack(stream, group, entry_id)


redis_client = RedisClient()
