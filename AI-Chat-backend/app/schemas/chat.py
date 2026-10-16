"""Chat schemas — messages, sessions, streaming."""

from pydantic import BaseModel, Field, field_validator
from typing import Optional
from uuid import UUID


class ChatRequest(BaseModel):
    version: int = Field(default=2, ge=1, le=2)
    persona_id: int
    session_id: Optional[int] = None
    client_message_id: Optional[str] = None
    message: str
    message_type: str = "text"
    media_url: Optional[str] = None
    persona_mode: bool = True
    roleplay_mode: bool = False
    provider: Optional[str] = None
    api_key: Optional[str] = None
    api_endpoint: Optional[str] = None
    model: Optional[str] = None

    @field_validator("client_message_id")
    @classmethod
    def validate_client_message_id(cls, value: Optional[str]) -> Optional[str]:
        if value is None or not value.strip():
            return None
        try:
            return str(UUID(value.strip()))
        except ValueError as exc:
            raise ValueError("client_message_id 必须是 UUID") from exc


class QueuedChatResponse(BaseModel):
    version: int = 2
    request_id: str
    client_message_id: str
    queue_id: str
    session_id: int
    user_message_id: int
    persona_name: str
    status: str = "queued"


class ChatJobResult(BaseModel):
    message_id: int
    content: str
    message_type: str = "text"
    media_url: Optional[str] = None
    created_at: str


class ChatJobError(BaseModel):
    code: str
    message: str
    retryable: bool = False


class ChatJobStatusResponse(BaseModel):
    version: int = 2
    request_id: str
    client_message_id: str
    session_id: int
    user_message_id: int
    status: str
    queue_id: Optional[str] = None
    attempt_count: int = Field(default=0, ge=0)
    result: Optional[ChatJobResult] = None
    error: Optional[ChatJobError] = None


class SessionBrief(BaseModel):
    id: int
    persona_id: int
    persona_name: str
    title: str
    created_at: str
    message_count: int = 0


class MessageItem(BaseModel):
    id: int
    role: str
    content: str
    created_at: str
    message_type: str = "text"
    media_url: Optional[str] = None


class SessionDetail(BaseModel):
    id: int
    persona_id: int
    persona_name: str
    title: str
    created_at: str
    messages: list[MessageItem]


class TransferAcceptResponse(BaseModel):
    message_id: int
    content: str
    status: str = "accepted"


class InputAssistRequest(BaseModel):
    text: str
    action: str
    persona_id: Optional[int] = None
    provider: Optional[str] = None
    api_key: Optional[str] = None
    api_endpoint: Optional[str] = None
    model: Optional[str] = None


class InputAssistResponse(BaseModel):
    text: str
