"""聊天路由 — 对话、流式输出、会话管理"""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.models import ChatSession, ConversationSummary, Favorite, Message
from app.schemas import (
    ChatRequest, ChatResponse,
    SessionBrief, SessionDetail, MessageItem,
)
from app.services.chat_service import ChatInput, ChatService, ChatServiceError
from app.utils.auth import get_current_user

router = APIRouter(prefix="/chat", tags=["聊天"])


# ===== 聊天 =====

@router.post("/send", response_model=ChatResponse)
def send_message(
    req: ChatRequest,
    db: Session = Depends(get_db),
    user_id: int = Depends(get_current_user),
):
    """发送消息，返回完整 AI 回复"""
    service = ChatService(db, user_id)
    try:
        result = service.send_message(ChatInput(
            persona_id=req.persona_id,
            session_id=req.session_id,
            client_message_id=req.client_message_id,
            message=req.message,
            message_type=req.message_type,
            media_url=req.media_url,
            persona_mode=req.persona_mode,
            roleplay_mode=req.roleplay_mode,
            provider=req.provider,
            api_key=req.api_key,
            api_endpoint=req.api_endpoint,
            model=req.model,
        ))
    except ChatServiceError as exc:
        raise HTTPException(exc.status_code, exc.detail) from exc

    return ChatResponse(
        session_id=result.session_id,
        reply=result.reply,
        persona_name=result.persona_name,
        message_id=result.message_id,
        message_type=result.message_type,
        media_url=result.media_url,
        affinity_score=result.affinity_score,
    )


# ===== 断线续传 =====

@router.get("/pending/{session_id}")
def get_pending_reply(
    session_id: int,
    db: Session = Depends(get_db),
    user_id: int = Depends(get_current_user),
):
    """客户端重连后获取最近一条 AI 回复（用于 WebSocket 断连后的恢复）"""
    session = db.query(ChatSession).filter(
        ChatSession.id == session_id,
        ChatSession.user_id == user_id,
    ).first()
    if not session:
        raise HTTPException(404, "会话不存在")

    last_ai = (
        db.query(Message)
        .filter(Message.session_id == session_id, Message.role == "ai")
        .order_by(Message.created_at.desc())
        .first()
    )
    if not last_ai:
        return {"reply": None, "session_id": session_id}
    return {
        "reply": last_ai.content,
        "session_id": session_id,
        "created_at": last_ai.created_at.isoformat(),
    }


# ===== 会话管理 =====

@router.get("/sessions", response_model=list[SessionBrief])
def list_sessions(
    db: Session = Depends(get_db),
    user_id: int = Depends(get_current_user),
):
    """获取用户的所有聊天会话"""
    sessions = (
        db.query(ChatSession)
        .filter(ChatSession.user_id == user_id)
        .order_by(ChatSession.created_at.desc())
        .all()
    )
    return [
        SessionBrief(
            id=s.id,
            persona_id=s.persona_id,
            persona_name=s.persona.name if s.persona else "",
            title=s.title or "",
            created_at=s.created_at.isoformat(),
            message_count=db.query(Message).filter(Message.session_id == s.id).count(),
        )
        for s in sessions
    ]


@router.get("/sessions/{session_id}", response_model=SessionDetail)
def get_session(
    session_id: int,
    db: Session = Depends(get_db),
    user_id: int = Depends(get_current_user),
):
    """获取会话详情（消息历史）"""
    session = db.query(ChatSession).filter(
        ChatSession.id == session_id, ChatSession.user_id == user_id
    ).first()
    if not session:
        raise HTTPException(404, "会话不存在")

    messages = (
        db.query(Message)
        .filter(Message.session_id == session_id)
        .order_by(Message.created_at, Message.id)
        .all()
    )
    return SessionDetail(
        id=session.id,
        persona_id=session.persona_id,
        persona_name=session.persona.name if session.persona else "",
        title=session.title or "",
        created_at=session.created_at.isoformat(),
        messages=[
            MessageItem(
                role=m.role,
                content=m.content,
                created_at=m.created_at.isoformat(),
                message_type=m.message_type or "text",
                media_url=m.media_url,
            )
            for m in messages
        ],
    )


@router.delete("/sessions/{session_id}", status_code=204)
def delete_session(
    session_id: int,
    db: Session = Depends(get_db),
    user_id: int = Depends(get_current_user),
):
    """删除会话"""
    session = db.query(ChatSession).filter(
        ChatSession.id == session_id, ChatSession.user_id == user_id
    ).first()
    if not session:
        raise HTTPException(404, "会话不存在")

    message_ids = [
        item.id
        for item in db.query(Message.id).filter(Message.session_id == session_id).all()
    ]
    favorite_filters = [Favorite.chat_id == session_id]
    if message_ids:
        favorite_filters.append(Favorite.message_id.in_(message_ids))
    db.query(Favorite).filter(
        Favorite.user_id == user_id,
        or_(*favorite_filters),
    ).delete(synchronize_session=False)
    db.query(ConversationSummary).filter(
        ConversationSummary.session_id == session_id
    ).delete(synchronize_session=False)
    db.query(Message).filter(Message.session_id == session_id).delete()
    db.delete(session)
    db.commit()
