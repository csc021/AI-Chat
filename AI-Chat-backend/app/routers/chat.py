"""聊天路由 — 对话、流式输出、会话管理"""

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import or_
from sqlalchemy.orm import Session
from uuid import UUID, uuid4

from app.database import get_db
from app.chat.job_state import fail_job, get_job_by_client_message_id, job_status_payload, persist_queue_id
from app.logging_utils import new_request_id, request_id_var, set_request_id
from app.models.models import ChatSession, ConversationSummary, Favorite, Message
from app.managers.queue_manager import chat_queue_manager
from app.schemas import (
    ChatRequest,
    ChatJobStatusResponse,
    InputAssistRequest,
    InputAssistResponse,
    QueuedChatResponse,
    SessionBrief, SessionDetail, MessageItem,
    TransferAcceptResponse,
)
from app.services.chat_service import ChatService
from app.managers.connection_manager import push_transfer_update_nowait
from app.chat.types import ChatInput, ChatServiceError
from app.utils.auth import get_current_user

router = APIRouter(prefix="/chat", tags=["聊天"])


# ===== 聊天 =====

@router.post("/send", response_model=QueuedChatResponse)
def send_message(
    req: ChatRequest,
    db: Session = Depends(get_db),
    user_id: int = Depends(get_current_user),
):
    """发送消息并写入 LLM 队列，AI 回复由后台 worker 生成后通过 WebSocket 推送。"""
    request_id = request_id_var.get()
    if not request_id or request_id == "-":
        request_id = new_request_id()
        set_request_id(request_id)
    client_message_id = req.client_message_id or str(uuid4())
    failed_user_message_id: int | None = None
    failed_session_id = req.session_id
    service = ChatService(db, user_id)
    try:
        payload, queued = service.build_queue_payload(ChatInput(
            persona_id=req.persona_id,
            session_id=req.session_id,
            client_message_id=client_message_id,
            message=req.message,
            message_type=req.message_type,
            media_url=req.media_url,
            persona_mode=req.persona_mode,
            roleplay_mode=req.roleplay_mode,
            provider=req.provider,
            api_key=req.api_key,
            api_endpoint=req.api_endpoint,
            model=req.model,
            request_id=request_id,
        ))
        failed_user_message_id = queued.user_message_id
        failed_session_id = queued.session_id
        if queued.should_enqueue:
            try:
                queue_id = chat_queue_manager.enqueue_chat(payload)
            except Exception as exc:
                fail_job(
                    db,
                    queued.user_message_id,
                    code="QUEUE_UNAVAILABLE",
                    message="消息队列暂时不可用",
                    request_id=request_id,
                    user_id=user_id,
                )
                raise ChatServiceError(503, "消息队列暂时不可用", "QUEUE_UNAVAILABLE") from exc
            persist_queue_id(db, queued.user_message_id, queue_id)
            queued.queue_id = queue_id
        else:
            queue_id = queued.queue_id or ""
    except ChatServiceError as exc:
        raise HTTPException(
            exc.status_code,
            {
                "type": "chat_error",
                "version": 2,
                "request_id": request_id,
                "client_message_id": client_message_id,
                "session_id": failed_session_id,
                "user_message_id": failed_user_message_id,
                "status": "failed",
                "code": exc.code,
                "message": exc.detail,
            },
        ) from exc

    return QueuedChatResponse(
        version=2,
        request_id=queued.request_id or request_id,
        client_message_id=queued.client_message_id or payload["client_message_id"],
        queue_id=queue_id,
        session_id=queued.session_id,
        user_message_id=queued.user_message_id,
        persona_name=queued.persona_name,
        status=queued.status,
    )


@router.get(
    "/jobs/by-client-message-id/{client_message_id}",
    response_model=ChatJobStatusResponse,
)
def get_chat_job_by_client_message_id(
    client_message_id: str,
    db: Session = Depends(get_db),
    user_id: int = Depends(get_current_user),
):
    """Return the durable job state used to reconcile a disconnected client."""
    try:
        canonical_client_message_id = str(UUID(client_message_id))
    except ValueError as exc:
        raise HTTPException(400, "client_message_id 必须是 UUID") from exc
    job = get_job_by_client_message_id(db, user_id, canonical_client_message_id)
    if job is None:
        raise HTTPException(404, "聊天请求不存在")
    return ChatJobStatusResponse(**job_status_payload(db, job))


# ===== 断线续传 =====

@router.get("/pending/{session_id}")
def get_pending_reply(
    session_id: int,
    after_message_id: int | None = Query(None),
    db: Session = Depends(get_db),
    user_id: int = Depends(get_current_user),
):
    """客户端重连后获取 AI 回复（用于 WebSocket 断连后的恢复）。"""
    session = db.query(ChatSession).filter(
        ChatSession.id == session_id,
        ChatSession.user_id == user_id,
    ).first()
    if not session:
        raise HTTPException(404, "会话不存在")

    if after_message_id:
        user_message = (
            db.query(Message)
            .filter(
                Message.id == after_message_id,
                Message.session_id == session_id,
                Message.role == "user",
            )
            .first()
        )
        if not user_message:
            raise HTTPException(404, "用户消息不存在")
        if user_message.status == "failed":
            return {
                "reply": None,
                "session_id": session_id,
                "status": "failed",
                "error_code": user_message.error_code,
                "error_message": user_message.error_message,
                "request_id": user_message.request_id,
                "client_message_id": user_message.client_message_id,
            }
        last_ai = (
            db.query(Message)
            .filter(Message.id == user_message.result_message_id, Message.role == "ai")
            .first()
            if user_message.result_message_id
            else None
        )
    else:
        last_ai = (
            db.query(Message)
            .filter(Message.session_id == session_id, Message.role == "ai")
            .order_by(Message.created_at.desc(), Message.id.desc())
            .first()
        )
    if not last_ai:
        status = None
        if after_message_id:
            user_message = db.query(Message).filter(Message.id == after_message_id).first()
            status = user_message.status if user_message else None
        return {"reply": None, "session_id": session_id, "status": status or "pending"}
    return {
        "reply": last_ai.content,
        "session_id": session_id,
        "message_id": last_ai.id,
        "message_type": last_ai.message_type or "text",
        "media_url": last_ai.media_url,
        "created_at": last_ai.created_at.isoformat(),
        "status": last_ai.status or "sent",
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
                id=m.id,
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


@router.post("/messages/{message_id}/transfer/accept", response_model=TransferAcceptResponse)
def accept_transfer(
    message_id: int,
    db: Session = Depends(get_db),
    user_id: int = Depends(get_current_user),
):
    """确认收取 AI 发来的模拟转账。"""
    service = ChatService(db, user_id)
    try:
        accepted_message_id, session_id, content = service.accept_transfer(message_id)
    except ChatServiceError as exc:
        raise HTTPException(exc.status_code, exc.detail) from exc
    push_transfer_update_nowait(user_id, session_id, accepted_message_id, content)
    return TransferAcceptResponse(message_id=accepted_message_id, content=content)


@router.post("/input-assist", response_model=InputAssistResponse)
def input_assist(
    req: InputAssistRequest,
    db: Session = Depends(get_db),
    user_id: int = Depends(get_current_user),
):
    """基于当前输入生成可编辑的改写结果。"""
    service = ChatService(db, user_id)
    try:
        text = service.assist_input(
            text=req.text,
            action=req.action,
            persona_id=req.persona_id,
            provider=req.provider,
            api_key=req.api_key,
            api_endpoint=req.api_endpoint,
            model=req.model,
        )
    except ChatServiceError as exc:
        raise HTTPException(exc.status_code, exc.detail) from exc
    return InputAssistResponse(text=text)
