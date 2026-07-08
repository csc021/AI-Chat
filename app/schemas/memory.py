"""Memory schemas — memory events CRUD."""

from datetime import datetime
from pydantic import BaseModel
from typing import Optional


class MemoryEventCreate(BaseModel):
    event_type: str = "key_event"
    title: str
    description: Optional[str] = None
    event_time: Optional[datetime] = None
    importance: int = 3


class MemoryEventUpdate(BaseModel):
    event_type: Optional[str] = None
    title: Optional[str] = None
    description: Optional[str] = None
    event_time: Optional[datetime] = None
    importance: Optional[int] = None
    confirmed: Optional[bool] = None


class MemoryEventResponse(BaseModel):
    id: int
    persona_id: int
    event_type: str
    title: str
    description: Optional[str] = None
    event_time: Optional[str] = None
    importance: int
    ai_generated: bool = False
    confirmed: bool = True
    created_at: str
    updated_at: str
