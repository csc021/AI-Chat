"""Schemas — domain-specific Pydantic models re-exported for backward compatibility."""

from app.schemas.auth import (
    ChangePasswordRequest,
    ForgotPasswordRequest,
    RefreshTokenRequest,
    ResetPasswordRequest,
    Token,
    UserLogin,
    UserRegister,
    UserResponse,
    UserUpdate,
)
from app.schemas.chat import (
    ChatRequest,
    ChatResponse,
    MessageItem,
    SessionBrief,
    SessionDetail,
)
from app.schemas.legal import (
    AgreementVersion,
    BalanceResponse,
    ComplaintRequest,
    ComplaintResponse,
    FavoriteCreate,
    FavoriteResponse,
    FeedbackRequest,
    RechargeRequest,
)
from app.schemas.media import (
    ActiveMessageResponse,
    ImageUploadResponse,
    UpdateCheckResponse,
)
from app.schemas.memory import (
    MemoryEventCreate,
    MemoryEventResponse,
    MemoryEventUpdate,
)
from app.schemas.persona import (
    PersonaCreate,
    PersonaResponse,
    SensitiveCheckResponse,
)
from app.schemas.system import (
    ApiConfigRequest,
    ApiStatusResponse,
    PingRequest,
    ProviderStatus,
)

__all__ = [
    "UserRegister", "UserLogin", "UserResponse", "Token",
    "RefreshTokenRequest", 
    "ForgotPasswordRequest", "ResetPasswordRequest", "ChangePasswordRequest",
    "UserUpdate",
    "ChatRequest", "ChatResponse", "SessionBrief", "MessageItem", "SessionDetail",
    "PersonaCreate", "PersonaResponse", "SensitiveCheckResponse",
    "MemoryEventCreate", "MemoryEventUpdate", "MemoryEventResponse",
    "ProviderStatus", "ApiStatusResponse", "PingRequest", "ApiConfigRequest",
    "ActiveMessageResponse", "ImageUploadResponse", "UpdateCheckResponse",
    "ComplaintRequest", "ComplaintResponse", "RechargeRequest",
    "BalanceResponse", "AgreementVersion", "FeedbackRequest",
    "FavoriteCreate", "FavoriteResponse",
]
