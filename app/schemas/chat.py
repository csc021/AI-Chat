"""Chat schemas — messages, sessions, streaming."""

from pydantic import BaseModel
from typing import Optional


class ChatRequest(BaseModel):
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


class QueuedChatResponse(BaseModel):
    queue_id: str
    session_id: int
    user_message_id: int
    persona_name: str
    status: str = "queued"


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
