# 用户认证路由 — 注册 / 登录 / 密码找回

import random
import string

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.models import User
from app.schemas import (
    UserRegister, UserLogin, UserResponse, Token,
    RefreshTokenRequest, ForgotPasswordRequest, ResetPasswordRequest,
)
from app.services.email_service import send_verification_email
from app.services.redis_client import redis_client
from app.utils.auth import (
    hash_password,
    verify_password,
    create_access_token,
    create_refresh_token,
    decode_refresh_token,
)

router = APIRouter(prefix="/auth", tags=["认证"])

VERIFY_TTL_SECONDS = 300
VERIFY_SEND_INTERVAL_SECONDS = 60
VERIFY_MAX_ATTEMPTS = 5


@router.post("/register", response_model=Token, status_code=201)
def register(data: UserRegister, db: Session = Depends(get_db)):
    """注册新用户 — 手机号或邮箱 + 密码 + 昵称"""
    if data.phone and db.query(User).filter(User.phone == data.phone).first():
        raise HTTPException(status_code=409, detail="该手机号已被注册")
    if data.email and db.query(User).filter(User.email == data.email).first():
        raise HTTPException(status_code=409, detail="该邮箱已被注册")

    user = User(
        phone=data.phone,
        email=data.email,
        password_hash=hash_password(data.password),
        nickname=data.nickname,
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    print(f"[SessionChain] register success user_id={user.id}")
    return _token_response(user)


@router.post("/login", response_model=Token)
def login(data: UserLogin, db: Session = Depends(get_db)):
    """登录 — 手机号或邮箱 + 密码"""
    user = db.query(User).filter(
        (User.phone == data.account) | (User.email == data.account)
    ).first()

    if not user or not verify_password(data.password, user.password_hash):
        print("[SessionChain] login failed invalid_credentials")
        raise HTTPException(status_code=401, detail="账号或密码错误")

    print(f"[SessionChain] login success user_id={user.id}")
    return _token_response(user)


@router.post("/refresh", response_model=Token)
def refresh_token(data: RefreshTokenRequest, db: Session = Depends(get_db)):
    """使用 refresh token 换取新的 access/refresh token"""
    user_id = decode_refresh_token(data.refresh_token)
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        print(f"[SessionChain] refresh failed missing_user user_id={user_id}")
        raise HTTPException(status_code=401, detail="用户不存在或已注销")
    print(f"[SessionChain] refresh success user_id={user.id}")
    return _token_response(user)


def _token_response(user: User) -> Token:
    return Token(
        access_token=create_access_token(user.id),
        refresh_token=create_refresh_token(user.id),
        user=UserResponse(
            id=user.id,
            nickname=user.nickname,
            phone=user.phone,
            email=user.email,
            avatar=user.avatar,
        ),
    )


# ============ 密码找回 ============

def _generate_code() -> str:
    """生成6位数字验证码"""
    return ''.join(random.choices(string.digits, k=6))


def _mask_account(account: str) -> str:
    """脱敏显示账号"""
    if len(account) <= 4:
        return account[0] + "***"
    return account[:2] + "***" + account[-2:]


def _verify_code_key(account: str) -> str:
    return f"verify:{account}"


def _verify_sent_key(account: str) -> str:
    return f"verify_sent:{account}"


def _verify_attempts_key(account: str) -> str:
    return f"reset_attempts:{account}"


@router.post("/forgot-password")
def forgot_password(data: ForgotPasswordRequest, db: Session = Depends(get_db)):
    """发送密码重置验证码"""
    if redis_client.get(_verify_sent_key(data.account)):
        raise HTTPException(status_code=429, detail="验证码发送过于频繁，请 60 秒后再试")

    user = db.query(User).filter(
        (User.phone == data.account) | (User.email == data.account)
    ).first()
    if not user:
        return {"message": f"验证码已发送至 {_mask_account(data.account)}，请查收（有效期5分钟）"}

    code = _generate_code()
    redis_client.set(_verify_code_key(data.account), code, ex=VERIFY_TTL_SECONDS)
    redis_client.set(_verify_sent_key(data.account), "1", ex=VERIFY_SEND_INTERVAL_SECONDS)
    redis_client.delete(_verify_attempts_key(data.account))

    target_email = user.email or (data.account if "@" in data.account else "")
    sent = False
    if target_email:
        try:
            sent = send_verification_email(target_email, code)
        except Exception as e:
            print(f"[DEV] 邮件发送失败，降级为控制台验证码: {e}")
    if not sent:
        print(f"[DEV] 验证码 for {data.account}: {code}")

    response = {
        "message": f"验证码已发送至 {_mask_account(data.account)}，请查收（有效期5分钟）",
    }
    if not sent:
        response["debug_code"] = code
    return response


@router.post("/reset-password")
def reset_password(data: ResetPasswordRequest, db: Session = Depends(get_db)):
    """验证码校验 + 重置密码"""
    attempts = redis_client.incr(_verify_attempts_key(data.account), ex=VERIFY_TTL_SECONDS)
    if attempts > VERIFY_MAX_ATTEMPTS:
        raise HTTPException(status_code=429, detail="验证码尝试次数过多，请重新获取验证码")

    stored = redis_client.get(_verify_code_key(data.account))
    if not stored:
        raise HTTPException(status_code=400, detail="请先获取验证码")

    if stored != data.code:
        raise HTTPException(status_code=400, detail="验证码错误")

    user = db.query(User).filter(
        (User.phone == data.account) | (User.email == data.account)
    ).first()
    if not user:
        raise HTTPException(status_code=404, detail="账号不存在")

    user.password_hash = hash_password(data.new_password)
    db.commit()
    redis_client.delete(_verify_code_key(data.account))
    redis_client.delete(_verify_attempts_key(data.account))

    return {"message": "密码重置成功，请使用新密码登录"}
