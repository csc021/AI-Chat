"""Auth schemas — registration, login, password reset."""

from pydantic import BaseModel
from typing import Optional


class UserRegister(BaseModel):
    phone: Optional[str] = None
    email: Optional[str] = None
    password: str
    nickname: str


class UserLogin(BaseModel):
    account: str  # 手机号或邮箱
    password: str


class UserResponse(BaseModel):
    id: int
    nickname: str
    phone: Optional[str] = None
    email: Optional[str] = None
    avatar: Optional[str] = None
    balance: int = 0
    total_conversations: int = 0
    days_used: int = 1


class Token(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    user: UserResponse


class RefreshTokenRequest(BaseModel):
    refresh_token: str


class ForgotPasswordRequest(BaseModel):
    account: str


class ResetPasswordRequest(BaseModel):
    account: str
    code: str
    new_password: str


class ChangePasswordRequest(BaseModel):
    old_password: str
    new_password: str


class UserUpdate(BaseModel):
    nickname: Optional[str] = None
    avatar: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
