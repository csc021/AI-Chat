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


class ChatResponse(BaseModel):
    session_id: int
    reply: str
    persona_name: str
    message_id: Optional[int] = None
    message_type: str = "text"
    media_url: Optional[str] = None
    affinity_score: Optional[int] = None


class SessionBrief(BaseModel):
    id: int
    persona_id: int
    persona_name: str
    title: str
    created_at: str
    message_count: int = 0


class MessageItem(BaseModel):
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
