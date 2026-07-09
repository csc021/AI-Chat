"""Queue payload mapping for chat jobs."""

from __future__ import annotations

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
        "llm_messages": prepared.llm_messages,
        "provider": prepared.provider,
        "model": prepared.model,
        "api_key": data.api_key,
        "api_endpoint": data.api_endpoint,
        "persona_mode": prepared.persona_mode,
        "roleplay_mode": prepared.roleplay_mode,
        "delay_seconds": prepared.delay_seconds,
        "affinity_score": prepared.affinity_score,
    }
    result = QueuedChatResult(
        queue_id="",
        session_id=prepared.session.id,
        user_message_id=prepared.user_message.id,
        persona_name=prepared.persona.name,
        status="queued",
    )
    return payload, result
