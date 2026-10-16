"""Queue payload mapping for chat jobs."""

from __future__ import annotations

import time
from typing import Any

from app.chat.types import ChatInput, PreparedChat, QueuedChatResult


def build_chat_queue_payload(
    user_id: int,
    data: ChatInput,
    prepared: PreparedChat,
) -> tuple[dict[str, Any], QueuedChatResult]:
    payload = {
        "user_id": user_id,
        "session_id": prepared.session.id,
        "session_created": prepared.session_created,
        "persona_id": prepared.persona.id,
        "persona_name": prepared.persona.name,
        "user_message_id": prepared.user_message.id,
        "client_message_id": prepared.user_message.client_message_id,
        "request_id": prepared.request_id or prepared.user_message.request_id,
        "provider": prepared.provider,
        "model": prepared.model,
        "message_type": prepared.user_message.message_type,
        "media_url": prepared.user_message.media_url,
        "api_config_encrypted": prepared.user_message.api_config_encrypted,
        "persona_mode": prepared.persona_mode,
        "roleplay_mode": prepared.roleplay_mode,
        "delay_seconds": prepared.delay_seconds,
        "affinity_score": prepared.affinity_score,
        "enqueued_at_ms": int(time.time() * 1000),
    }
    result = QueuedChatResult(
        queue_id=prepared.user_message.queue_id or "",
        session_id=prepared.session.id,
        user_message_id=prepared.user_message.id,
        persona_name=prepared.persona.name,
        status=prepared.user_message.status,
        request_id=prepared.request_id or prepared.user_message.request_id,
        client_message_id=prepared.user_message.client_message_id,
        should_enqueue=prepared.should_enqueue,
        duplicate=prepared.duplicate,
    )
    return payload, result
