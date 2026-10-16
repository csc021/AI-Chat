"""Shared chat service data types."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from app.models.models import ChatSession, Message, Persona


@dataclass
class ChatInput:
    persona_id: int
    message: str
    session_id: int | None = None
    message_type: str = "text"
    media_url: str | None = None
    persona_mode: bool = True
    roleplay_mode: bool = False
    provider: str | None = None
    api_key: str | None = None
    api_endpoint: str | None = None
    model: str | None = None
    client_message_id: str | None = None
    request_id: str | None = None


@dataclass
class PreparedChat:
    session: ChatSession
    session_created: bool
    persona: Persona
    user_message: Message
    llm_messages: list[dict]
    provider: str
    client: Any
    model: str
    persona_mode: bool
    roleplay_mode: bool
    delay_seconds: int | None
    affinity_score: int | None
    request_id: str | None = None
    should_enqueue: bool = True
    duplicate: bool = False


@dataclass
class ChatResult:
    session_id: int
    reply: str
    persona_name: str
    message_id: int | None
    message_type: str
    media_url: str | None
    affinity_score: int | None
    transfer_update_message_id: int | None = None
    transfer_update_content: str | None = None
    request_id: str | None = None
    client_message_id: str | None = None
    user_message_id: int | None = None
    status: str = "sent"


@dataclass
class QueuedChatResult:
    queue_id: str
    session_id: int
    user_message_id: int
    persona_name: str
    status: str
    request_id: str | None = None
    client_message_id: str | None = None
    should_enqueue: bool = True
    duplicate: bool = False


class ChatServiceError(Exception):
    def __init__(self, status_code: int, detail: str, code: str = "CHAT_ERROR") -> None:
        super().__init__(detail)
        self.status_code = status_code
        self.detail = detail
        self.code = code
