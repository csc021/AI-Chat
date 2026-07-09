"""Redis Stream queue manager for LLM chat tasks."""

from __future__ import annotations

import json
from typing import Any

from app.config import LLM_QUEUE_GROUP, LLM_QUEUE_STREAM, LLM_WORKER_BLOCK_MS
from app.infra.redis_client import redis_client


class ChatQueueManager:
    def __init__(self, stream: str = LLM_QUEUE_STREAM, group: str = LLM_QUEUE_GROUP) -> None:
        self.stream = stream
        self.group = group
        self._group_ready = False

    def ensure_group(self) -> None:
        if self._group_ready:
            return
        redis_client.xgroup_create(self.stream, self.group)
        self._group_ready = True

    def enqueue_chat(self, payload: dict[str, Any]) -> str:
        self.ensure_group()
        return redis_client.xadd(self.stream, {"payload": json.dumps(payload, ensure_ascii=False)})

    def read_chat(self, consumer: str) -> tuple[str, dict[str, Any]] | None:
        self.ensure_group()
        entries = redis_client.xreadgroup(
            self.stream,
            self.group,
            consumer,
            count=1,
            block_ms=LLM_WORKER_BLOCK_MS,
        )
        if not entries:
            return None
        entry_id, fields = entries[0]
        raw_payload = fields.get("payload") if isinstance(fields, dict) else None
        if not raw_payload:
            self.ack(entry_id)
            return None
        return entry_id, json.loads(raw_payload)

    def ack(self, entry_id: str) -> None:
        redis_client.xack(self.stream, self.group, entry_id)


chat_queue_manager = ChatQueueManager()

