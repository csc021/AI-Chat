"""Redis client with in-memory fallback.

The fallback keeps local development usable when Redis is not installed. In
production, configure REDIS_URL and run Redis for persistence and shared limits.
"""

from __future__ import annotations

import time
from collections import deque
from threading import Lock
from typing import Any

from app.config import REDIS_ALLOW_MEMORY_FALLBACK, REDIS_MAX_CONNECTIONS, REDIS_URL

try:
    import redis
except Exception:  # pragma: no cover - dependency may be absent in old envs
    redis = None


class RedisUnavailableError(RuntimeError):
    pass


class RedisClient:
    def __init__(self, allow_memory_fallback: bool | None = None) -> None:
        self._client: Any | None = None
        self._allow_memory_fallback = (
            REDIS_ALLOW_MEMORY_FALLBACK
            if allow_memory_fallback is None
            else allow_memory_fallback
        )
        self._memory: dict[str, tuple[Any, float | None]] = {}
        self._streams: dict[str, deque[tuple[str, dict[str, Any]]]] = {}
        self._stream_pending: dict[tuple[str, str], dict[str, dict[str, Any]]] = {}
        self._stream_seq = 0
        self._stream_lock = Lock()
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
                mode = "memory fallback" if self._allow_memory_fallback else "fail-closed mode"
                print(f"[Redis] unavailable, using {mode}: {exc}")

    @property
    def available(self) -> bool:
        return self._client is not None

    def get(self, key: str) -> Any | None:
        if self._client is not None:
            return self._client.get(key)
        self._require_memory_fallback()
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
        self._require_memory_fallback()
        expires_at = time.time() + ex if ex else None
        self._memory[key] = (value, expires_at)

    def delete(self, key: str) -> None:
        if self._client is not None:
            self._client.delete(key)
            return
        self._require_memory_fallback()
        self._memory.pop(key, None)

    def incr(self, key: str, ex: int | None = None) -> int:
        if self._client is not None:
            value = int(self._client.incr(key))
            if value == 1 and ex:
                self._client.expire(key, ex)
            return value
        self._require_memory_fallback()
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
        return False

    def xgroup_create(self, stream: str, group: str) -> None:
        if self._client is None:
            self._require_memory_fallback()
            self._streams.setdefault(stream, deque())
            self._stream_pending.setdefault((stream, group), {})
            return
        try:
            self._client.xgroup_create(stream, group, id="0", mkstream=True)
        except Exception as exc:
            if "BUSYGROUP" not in str(exc):
                raise

    def xadd(self, stream: str, fields: dict[str, Any]) -> str:
        if self._client is not None:
            return str(self._client.xadd(stream, fields))
        self._require_memory_fallback()
        with self._stream_lock:
            self._stream_seq += 1
            entry_id = f"{int(time.time() * 1000)}-{self._stream_seq}"
            self._streams.setdefault(stream, deque()).append((entry_id, dict(fields)))
        return entry_id

    def xadd_once(
        self,
        stream: str,
        fields: dict[str, Any],
        dedupe_key: str,
        ttl_seconds: int,
    ) -> tuple[str, bool]:
        """Atomically XADD once for a bounded idempotency key."""
        if self._client is not None:
            script = """
                local existing = redis.call('GET', KEYS[1])
                if existing then
                    local entries = redis.call('XRANGE', KEYS[2], existing, existing, 'COUNT', 1)
                    if #entries > 0 then
                        return {existing, '0'}
                    end
                    redis.call('DEL', KEYS[1])
                end
                local entry_id = redis.call('XADD', KEYS[2], '*', unpack(ARGV, 2))
                redis.call('SET', KEYS[1], entry_id, 'EX', ARGV[1])
                return {entry_id, '1'}
            """
            flattened = [item for pair in fields.items() for item in pair]
            result = self._client.eval(
                script,
                2,
                dedupe_key,
                stream,
                max(1, ttl_seconds),
                *flattened,
            )
            return str(result[0]), str(result[1]) == "1"

        self._require_memory_fallback()
        with self._stream_lock:
            existing = self._memory.get(dedupe_key)
            if existing is not None:
                value, expires_at = existing
                if expires_at is None or expires_at > time.time():
                    entry_id = str(value)
                    queued = any(
                        candidate_id == entry_id
                        for candidate_id, _ in self._streams.setdefault(stream, deque())
                    )
                    pending = any(
                        entry_id in records
                        for (pending_stream, _), records in self._stream_pending.items()
                        if pending_stream == stream
                    )
                    if queued or pending:
                        return entry_id, False
                self._memory.pop(dedupe_key, None)
            self._stream_seq += 1
            entry_id = f"{int(time.time() * 1000)}-{self._stream_seq}"
            self._streams.setdefault(stream, deque()).append((entry_id, dict(fields)))
            self._memory[dedupe_key] = (
                entry_id,
                time.time() + max(1, ttl_seconds),
            )
            return entry_id, True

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

        self._require_memory_fallback()
        deadline = time.time() + (block_ms / 1000)
        queue = self._streams.setdefault(stream, deque())
        while True:
            with self._stream_lock:
                if queue:
                    entry_id, fields = queue.popleft()
                    self._stream_pending.setdefault((stream, group), {})[entry_id] = {
                        "fields": fields,
                        "consumer": consumer,
                        "delivered_at": time.monotonic(),
                        "deliveries": 1,
                    }
                    return [(entry_id, dict(fields))]
            if time.time() >= deadline:
                break
            time.sleep(0.05)
        return []

    def xautoclaim(
        self,
        stream: str,
        group: str,
        consumer: str,
        min_idle_ms: int,
        count: int = 1,
    ) -> list[tuple[str, dict[str, Any]]]:
        if self._client is not None:
            response = self._client.xautoclaim(
                name=stream,
                groupname=group,
                consumername=consumer,
                min_idle_time=min_idle_ms,
                start_id="0-0",
                count=count,
            )
            entries = response[1] if response and len(response) > 1 else []
            return [(entry_id, fields) for entry_id, fields in entries]

        self._require_memory_fallback()
        now = time.monotonic()
        claimed: list[tuple[str, dict[str, Any]]] = []
        with self._stream_lock:
            pending = self._stream_pending.setdefault((stream, group), {})
            for entry_id, record in pending.items():
                idle_ms = (now - float(record["delivered_at"])) * 1000
                if idle_ms < min_idle_ms:
                    continue
                record["consumer"] = consumer
                record["delivered_at"] = now
                record["deliveries"] = int(record["deliveries"]) + 1
                claimed.append((entry_id, dict(record["fields"])))
                if len(claimed) >= count:
                    break
        return claimed

    def xdelivery_count(self, stream: str, group: str, entry_id: str) -> int:
        if self._client is not None:
            records = self._client.xpending_range(
                name=stream,
                groupname=group,
                min=entry_id,
                max=entry_id,
                count=1,
            )
            if not records:
                return 1
            record = records[0]
            return int(record.get("times_delivered") or record.get("delivery_count") or 1)
        self._require_memory_fallback()
        with self._stream_lock:
            record = self._stream_pending.setdefault((stream, group), {}).get(entry_id)
            return int(record["deliveries"]) if record else 1

    def xack(self, stream: str, group: str, entry_id: str) -> None:
        if self._client is not None:
            self._client.xack(stream, group, entry_id)
            return
        self._require_memory_fallback()
        with self._stream_lock:
            self._stream_pending.setdefault((stream, group), {}).pop(entry_id, None)

    def xdel(self, stream: str, entry_id: str) -> None:
        if self._client is not None:
            self._client.xdel(stream, entry_id)
            return
        self._require_memory_fallback()
        with self._stream_lock:
            queue = self._streams.setdefault(stream, deque())
            self._streams[stream] = deque(
                item for item in queue if item[0] != entry_id
            )

    def _require_memory_fallback(self) -> None:
        if not self._allow_memory_fallback:
            raise RedisUnavailableError("Redis unavailable and memory fallback is disabled")


redis_client = RedisClient()
