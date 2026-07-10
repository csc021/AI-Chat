"""Redis Stream queue manager for LLM chat tasks."""

from __future__ import annotations

import json
from typing import Any

from app.config import (
    LLM_QUEUE_DEDUPE_TTL_SECONDS,
    LLM_QUEUE_DLQ_STREAM,
    LLM_QUEUE_GROUP,
    LLM_QUEUE_STREAM,
    LLM_QUEUE_VISIBILITY_TIMEOUT_SECONDS,
    LLM_WORKER_BLOCK_MS,
)
from app.infra.redis_client import redis_client
from app.utils.credential_envelope import (
    CredentialEnvelopeError,
    decrypt_api_config,
    encrypt_api_config,
)


class QueueCredentialError(RuntimeError):
    pass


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
        return self.enqueue_chat_with_status(payload)[0]

    def enqueue_chat_with_status(self, payload: dict[str, Any]) -> tuple[str, bool]:
        self.ensure_group()
        queued_payload = self._protect_credentials(payload)
        fields = {"payload": json.dumps(queued_payload, ensure_ascii=False)}
        user_id = queued_payload.get("user_id")
        client_message_id = queued_payload.get("client_message_id")
        if user_id is not None and client_message_id:
            return redis_client.xadd_once(
                self.stream,
                fields,
                dedupe_key=f"llm:chat:enqueued:{user_id}:{client_message_id}",
                ttl_seconds=LLM_QUEUE_DEDUPE_TTL_SECONDS,
            )
        return redis_client.xadd(self.stream, fields), True

    def read_chat(self, consumer: str) -> tuple[str, dict[str, Any]] | None:
        self.ensure_group()
        entries = redis_client.xautoclaim(
            self.stream,
            self.group,
            consumer,
            min_idle_ms=LLM_QUEUE_VISIBILITY_TIMEOUT_SECONDS * 1000,
            count=1,
        )
        reclaimed = bool(entries)
        if not entries:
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
        try:
            payload = json.loads(raw_payload)
        except (TypeError, json.JSONDecodeError):
            self.ack(entry_id)
            return None
        payload["_queue_reclaimed"] = reclaimed
        payload["_queue_delivery_count"] = redis_client.xdelivery_count(
            self.stream,
            self.group,
            entry_id,
        )
        payload["_reclaimed"] = payload["_queue_reclaimed"]
        payload["_delivery_count"] = payload["_queue_delivery_count"]
        return entry_id, payload

    def ack(self, entry_id: str) -> None:
        redis_client.xack(self.stream, self.group, entry_id)
        redis_client.xdel(self.stream, entry_id)

    def dead_letter(self, entry_id: str, payload: dict[str, Any], reason: str) -> str:
        safe_payload = dict(payload)
        safe_payload.pop("api_key", None)
        safe_payload.pop("api_config_encrypted", None)
        return redis_client.xadd(LLM_QUEUE_DLQ_STREAM, {
            "source_stream": self.stream,
            "source_entry_id": entry_id,
            "reason": reason,
            "payload": json.dumps(safe_payload, ensure_ascii=False),
        })

    def resolve_credentials(self, payload: dict[str, Any]) -> dict[str, Any]:
        envelope = payload.get("api_config_encrypted")
        if not envelope:
            return payload
        try:
            credentials = decrypt_api_config(str(envelope)) or {}
        except CredentialEnvelopeError as exc:
            raise QueueCredentialError(str(exc)) from exc
        resolved = dict(payload)
        resolved.update(credentials)
        if credentials.get("endpoint"):
            resolved["api_endpoint"] = credentials["endpoint"]
        return resolved

    def release_credentials(self, payload: dict[str, Any]) -> None:
        # The encrypted envelope is cleared from the database by the terminal CAS.
        return None

    @staticmethod
    def _protect_credentials(payload: dict[str, Any]) -> dict[str, Any]:
        queued_payload = dict(payload)
        envelope = queued_payload.get("api_config_encrypted") or encrypt_api_config(
            provider=queued_payload.get("provider"),
            api_key=queued_payload.get("api_key"),
            endpoint=queued_payload.get("api_endpoint"),
            model=queued_payload.get("model"),
        )
        queued_payload.pop("api_key", None)
        queued_payload.pop("api_endpoint", None)
        if envelope:
            queued_payload["api_config_encrypted"] = envelope
        return queued_payload


chat_queue_manager = ChatQueueManager()
