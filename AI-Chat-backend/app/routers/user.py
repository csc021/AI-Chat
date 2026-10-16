# 用户路由 — 个人信息获取 / 更新 / 修改密码 / 充值 / 头像上传

import os
import uuid
from pathlib import Path
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, UploadFile, File
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.models import (
    ActiveMessage,
    ChatSession,
    ComplaintReport,
    ConversationSummary,
    Favorite,
    LlmRequestLog,
    MemoryEmbedding,
    MemoryEvent,
    Message,
    Persona,
    ScheduledTask,
    User,
    UserAgreement,
    UserPersonaAffinity,
)
from app.schemas import (
    UserResponse, UserUpdate, ChangePasswordRequest, RechargeRequest,
    BalanceResponse, FeedbackRequest, ComplaintResponse,
)
from app.utils.auth import get_current_user, hash_password, verify_password

router = APIRouter(prefix="/user", tags=["用户"])

# 头像存储目录
AVATAR_DIR = Path(__file__).resolve().parent.parent.parent / "static" / "avatars"
AVATAR_DIR.mkdir(parents=True, exist_ok=True)

# 简易充值码字典（开发测试用，正式环境应接入支付网关）
_RECHARGE_CODES = {
    "MIRROR2026": 100,
    "JING666": 500,
    "JING888": 1000,
    "VIP2026": 2000,
}

def _days_used(user: User) -> int:
    created_at = user.created_at or datetime.now(timezone.utc)
    if created_at.tzinfo is None:
        created_at = created_at.replace(tzinfo=timezone.utc)
    return max(1, (datetime.now(timezone.utc) - created_at).days + 1)

def _user_response(db: Session, user: User) -> UserResponse:
    return UserResponse(
        id=user.id,
        nickname=user.nickname,
        phone=user.phone,
        email=user.email,
        avatar=user.avatar,
        balance=user.balance or 0,
        total_conversations=db.query(ChatSession).filter(ChatSession.user_id == user.id).count(),
        days_used=_days_used(user),
    )

def _delete_user_chats(db: Session, user_id: int) -> int:
    sessions = db.query(ChatSession).filter(ChatSession.user_id == user_id).all()
    session_ids = [s.id for s in sessions]
    if session_ids:
        db.query(Favorite).filter(Favorite.user_id == user_id).delete(synchronize_session=False)
        db.query(ConversationSummary).filter(
            ConversationSummary.session_id.in_(session_ids)
        ).delete(synchronize_session=False)
        db.query(Message).filter(Message.session_id.in_(session_ids)).delete(synchronize_session=False)
    count = len(sessions)
    db.query(ChatSession).filter(ChatSession.user_id == user_id).delete(synchronize_session=False)
    return count


def _delete_user_persona_data(db: Session, user_id: int) -> None:
    persona_ids = [
        item.id
        for item in db.query(Persona.id).filter(Persona.user_id == user_id).all()
    ]

    db.query(ScheduledTask).filter(ScheduledTask.user_id == user_id).delete(synchronize_session=False)
    db.query(MemoryEmbedding).filter(MemoryEmbedding.user_id == user_id).delete(synchronize_session=False)
    db.query(MemoryEvent).filter(MemoryEvent.user_id == user_id).delete(synchronize_session=False)
    db.query(ActiveMessage).filter(ActiveMessage.user_id == user_id).delete(synchronize_session=False)
    db.query(UserPersonaAffinity).filter(UserPersonaAffinity.user_id == user_id).delete(synchronize_session=False)
    if persona_ids:
        db.query(Persona).filter(Persona.id.in_(persona_ids)).delete(synchronize_session=False)
    db.query(LlmRequestLog).filter(LlmRequestLog.user_id == user_id).update(
        {LlmRequestLog.user_id: None},
        synchronize_session=False,
    )


@router.get("/me", response_model=UserResponse)
def get_me(
    db: Session = Depends(get_db),
    user_id: int = Depends(get_current_user),
):
    """获取当前登录用户信息"""
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="用户不存在")
    return _user_response(db, user)


@router.put("/me", response_model=UserResponse)
def update_me(
    data: UserUpdate,
    db: Session = Depends(get_db),
    user_id: int = Depends(get_current_user),
):
    """更新当前用户信息（昵称、头像、邮箱、手机号）"""
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="用户不存在")

    if data.nickname is not None:
        user.nickname = data.nickname
    if data.avatar is not None:
        user.avatar = data.avatar
    if data.email is not None:
        existing = db.query(User).filter(User.email == data.email, User.id != user_id).first()
        if existing:
            raise HTTPException(status_code=409, detail="该邮箱已被使用")
        user.email = data.email
    if data.phone is not None:
        existing = db.query(User).filter(User.phone == data.phone, User.id != user_id).first()
        if existing:
            raise HTTPException(status_code=409, detail="该手机号已被使用")
        user.phone = data.phone

    db.commit()
    db.refresh(user)
    return _user_response(db, user)


@router.get("/me/balance", response_model=BalanceResponse)
def get_balance(
    db: Session = Depends(get_db),
    user_id: int = Depends(get_current_user),
):
    """获取当前用户余额"""
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="用户不存在")
    return BalanceResponse(balance=user.balance or 0)


@router.post("/me/recharge", response_model=BalanceResponse)
def recharge(
    req: RechargeRequest,
    db: Session = Depends(get_db),
    user_id: int = Depends(get_current_user),
):
    """充值（使用充值码）"""
    code = req.code.strip().upper()
    if code not in _RECHARGE_CODES:
        raise HTTPException(status_code=400, detail="无效的充值码")

    points = _RECHARGE_CODES[code]
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="用户不存在")

    user.balance = (user.balance or 0) + points
    db.commit()
    db.refresh(user)
    return BalanceResponse(balance=user.balance)


@router.put("/me/password")
def change_password(
    data: ChangePasswordRequest,
    db: Session = Depends(get_db),
    user_id: int = Depends(get_current_user),
):
    """修改密码"""
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="用户不存在")

    if not verify_password(data.old_password, user.password_hash):
        raise HTTPException(status_code=400, detail="原密码错误")

    user.password_hash = hash_password(data.new_password)
    db.commit()

    return {"message": "密码修改成功"}


@router.post("/me/avatar", response_model=UserResponse)
async def upload_avatar(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    user_id: int = Depends(get_current_user),
):
    """上传用户头像（图片文件）"""
    allowed_types = {"image/jpeg", "image/png", "image/gif", "image/webp", "image/bmp", "image/heic", "image/heif", "image/avif", "image/tiff"}
    if file.content_type and file.content_type not in allowed_types and not (file.content_type.startswith("image/")):
        raise HTTPException(status_code=400, detail=f"不支持的图片格式: {file.content_type}")

    content = await file.read()
    if len(content) > 5 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="头像文件过大，最大支持 5MB")

    ext = os.path.splitext(file.filename or "avatar.jpg")[1] or ".jpg"
    filename = f"{uuid.uuid4().hex}{ext}"
    filepath = AVATAR_DIR / filename

    with open(filepath, "wb") as f:
        f.write(content)

    avatar_url = f"/static/avatars/{filename}"
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="用户不存在")

    user.avatar = avatar_url
    db.commit()
    db.refresh(user)

    return _user_response(db, user)

@router.delete("/me/chats")
def delete_my_chats(
    db: Session = Depends(get_db),
    user_id: int = Depends(get_current_user),
):
    """删除当前用户全部聊天记录，保留账号和角色"""
    deleted = _delete_user_chats(db, user_id)
    db.commit()
    return {"message": "聊天记录已删除", "deleted_sessions": deleted}

@router.delete("/me")
def delete_me(
    db: Session = Depends(get_db),
    user_id: int = Depends(get_current_user),
):
    """注销当前账号并删除账号关联数据"""
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="用户不存在")

    _delete_user_chats(db, user_id)
    _delete_user_persona_data(db, user_id)
    db.query(UserAgreement).filter(UserAgreement.user_id == user_id).delete(synchronize_session=False)
    db.delete(user)
    db.commit()
    return {"message": "账号已删除"}

@router.post("/me/feedback", response_model=ComplaintResponse, status_code=201)
def submit_feedback(
    req: FeedbackRequest,
    db: Session = Depends(get_db),
    user_id: int = Depends(get_current_user),
):
    """提交帮助与反馈"""
    if not req.content.strip():
        raise HTTPException(status_code=400, detail="请填写反馈内容")
    user = db.query(User).filter(User.id == user_id).first()
    contact = (req.contact or user.email or user.phone or f"user:{user_id}").strip()
    report = ComplaintReport(
        reporter_name=user.nickname if user else f"user:{user_id}",
        reporter_contact=contact,
        infringing_content_type="feedback",
        infringing_content_id=None,
        description=req.content.strip(),
    )
    db.add(report)
    db.commit()
    db.refresh(report)
    return ComplaintResponse(
        id=report.id,
        status=report.status,
        message="反馈已提交，我们会尽快处理。",
    )
