"""Legal & user balance schemas."""

from pydantic import BaseModel
from typing import Optional


class ComplaintRequest(BaseModel):
    reporter_name: str
    reporter_contact: str
    infringing_content_type: str
    infringing_content_id: Optional[int] = None
    description: str
    evidence: Optional[str] = None


class ComplaintResponse(BaseModel):
    id: int
    status: str
    message: str


class RechargeRequest(BaseModel):
    code: str


class BalanceResponse(BaseModel):
    balance: int


class AgreementVersion(BaseModel):
    agreement_type: str
    version: str
    content: str
    updated_at: str


class FeedbackRequest(BaseModel):
    contact: Optional[str] = None
    content: str


class FavoriteCreate(BaseModel):
    chat_id: Optional[int] = None
    message_id: Optional[int] = None
    content_preview: str
    role: Optional[str] = None
    persona_name: Optional[str] = None


class FavoriteResponse(BaseModel):
    id: int
    chat_id: Optional[int] = None
    message_id: Optional[int] = None
    content_preview: str
    role: Optional[str] = None
    persona_name: Optional[str] = None
    created_at: str
