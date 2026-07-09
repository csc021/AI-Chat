"""Media & update schemas."""

from pydantic import BaseModel
from typing import Optional


class ActiveMessageResponse(BaseModel):
    id: int
    persona_id: int
    content: str
    trigger_type: str
    created_at: str


class ImageUploadResponse(BaseModel):
    url: str


class VoiceOptionResponse(BaseModel):
    id: str
    name: str
    description: str = ""


class UpdateCheckResponse(BaseModel):
    has_update: bool
    latest_version: str
    download_url: Optional[str] = None
    release_notes: str = ""
    file_size: int = 0
    sha256: Optional[str] = None
    force_update: bool = False
