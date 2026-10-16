"""Persona schemas — persona creation, listing."""

from pydantic import BaseModel
from typing import Optional


class PersonaCreate(BaseModel):
    name: str
    chat_log_text: str
    avatar: Optional[str] = None
    consent_agreed: bool = False


class PersonaResponse(BaseModel):
    id: int
    name: str
    avatar: Optional[str] = None
    persona_data: Optional[dict] = None
    created_at: str
    source_type: str = "uploaded"
    affinity_score: Optional[int] = None
    last_message: Optional[dict] = None
    unread_count: int = 0


class SensitiveCheckResponse(BaseModel):
    has_sensitive: bool
    categories: dict = {}
    redacted: bool = False
    warning: Optional[str] = None
