"""System schemas — API status, ping, config."""

from pydantic import BaseModel
from typing import Optional


class ProviderStatus(BaseModel):
    name: str
    model: Optional[str] = None
    latency_ms: Optional[int] = None
    status: str


class ApiStatusResponse(BaseModel):
    current_provider: str
    model: str
    providers: list[ProviderStatus]


class PingRequest(BaseModel):
    provider: Optional[str] = None
    endpoint: Optional[str] = None
    api_key: Optional[str] = None
    model: Optional[str] = None


class ApiConfigRequest(BaseModel):
    provider: str
    endpoint: Optional[str] = None
    api_key: Optional[str] = None
    model: Optional[str] = None
