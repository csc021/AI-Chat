"""Persistence helpers for durable chat job state."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.models.models import ChatSession, Message

TERMINAL_STATUSES = frozenset({"sent", "failed"})
ACTIVE_STATUSES = frozenset({"queued", "generating"})

RETRYABLE_ERROR_CODES = frozenset({
    "LLM_BUSY",
    "LLM_TIMEOUT",
    "LLM_RATE_LIMITED",
    "LLM_CONNECTION_FAILED",
    "LLM_PROVIDER_ERROR",
    "QUEUE_UNAVAILABLE",
    "CHAT_INTERNAL_ERROR",
    "VISION_FAILED",
    "AUDIO_TRANSCRIPTION_FAILED",
    "VIDEO_ANALYSIS_FAILED",
    "TTS_FAILED",
    "IMAGE_GENERATION_FAILED",
    "IMAGE_RATE_LIMITED",
})


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def get_job_by_client_message_id(
    db: Session,
    user_id: int,
    client_message_id: str,
) -> Message | None:
    return (
        db.query(Message)
        .filter(
            Message.user_id == user_id,
            Message.role == "user",
            Message.client_message_id == client_message_id,
        )
        .first()
    )


def get_owned_job(db: Session, user_id: int, message_id: int) -> Message | None:
    return (
        db.query(Message)
        .join(ChatSession, Message.session_id == ChatSession.id)
        .filter(
            Message.id == message_id,
            Message.role == "user",
            ChatSession.user_id == user_id,
        )
        .first()
    )


def persist_queue_id(db: Session, message_id: int, queue_id: str) -> bool:
    updated = (
        db.query(Message)
        .filter(
            Message.id == message_id,
            Message.role == "user",
            Message.status == "queued",
            or_(Message.queue_id.is_(None), Message.queue_id == ""),
        )
        .update(
            {Message.queue_id: queue_id, Message.updated_at: utcnow()},
            synchronize_session=False,
        )
    )
    db.commit()
    return updated == 1


def fail_job(
    db: Session,
    message_id: int,
    *,
    code: str,
    message: str,
    request_id: str | None = None,
    expected_processing_token: str | None = None,
    user_id: int | None = None,
) -> bool:
    """CAS an active job into its irreversible failed terminal state."""
    db.rollback()
    values: dict[Any, Any] = {
        Message.status: "failed",
        Message.error_code: code,
        Message.error_message: message,
        Message.finished_at: utcnow(),
        Message.api_config_encrypted: None,
        Message.processing_token: None,
        Message.updated_at: utcnow(),
    }
    if request_id:
        values[Message.request_id] = request_id
    query = db.query(Message).filter(
        Message.id == message_id,
        Message.role == "user",
        Message.status.in_(ACTIVE_STATUSES),
    )
    if expected_processing_token is not None:
        query = query.filter(Message.processing_token == expected_processing_token)
    if user_id is not None:
        query = query.filter(Message.user_id == user_id)
    updated = query.update(values, synchronize_session=False)
    db.commit()
    return updated == 1


def record_delivery(
    db: Session,
    message_id: int,
    request_id: str | None = None,
    user_id: int | None = None,
) -> Message | None:
    values: dict[Any, Any] = {
        Message.attempt_count: Message.attempt_count + 1,
        Message.updated_at: utcnow(),
    }
    if request_id:
        values[Message.request_id] = request_id
    query = db.query(Message).filter(
        Message.id == message_id,
        Message.role == "user",
        Message.status.in_(ACTIVE_STATUSES),
    )
    if user_id is not None:
        query = query.filter(Message.user_id == user_id)
    query.update(values, synchronize_session=False)
    db.commit()
    result_query = db.query(Message).filter(Message.id == message_id)
    if user_id is not None:
        result_query = result_query.filter(Message.user_id == user_id)
    return result_query.first()


def retryable_error(code: str | None) -> bool:
    return bool(code and code in RETRYABLE_ERROR_CODES)


def job_status_payload(db: Session, job: Message) -> dict[str, Any]:
    result = None
    if job.result_message_id:
        reply = db.query(Message).filter(
            Message.id == job.result_message_id,
            Message.session_id == job.session_id,
            Message.role == "ai",
        ).first()
        if reply is not None:
            result = {
                "message_id": reply.id,
                "content": reply.content,
                "message_type": reply.message_type or "text",
                "media_url": reply.media_url,
                "created_at": reply.created_at.isoformat(),
            }
    error = None
    if job.status == "failed":
        error = {
            "code": job.error_code or "CHAT_INTERNAL_ERROR",
            "message": job.error_message or "消息处理失败",
            "retryable": retryable_error(job.error_code),
        }
    return {
        "version": 2,
        "request_id": job.request_id or "-",
        "client_message_id": job.client_message_id or "",
        "session_id": job.session_id,
        "user_message_id": job.id,
        "status": job.status,
        "queue_id": job.queue_id,
        "attempt_count": job.attempt_count or 0,
        "result": result,
        "error": error,
    }


def terminal_event(db: Session, job: Message, affinity_score: int | None = None) -> dict[str, Any] | None:
    status = job_status_payload(db, job)
    common = {
        "version": 2,
        "request_id": status["request_id"],
        "client_message_id": status["client_message_id"],
        "session_id": status["session_id"],
        "user_message_id": status["user_message_id"],
    }
    if job.status == "sent" and status["result"]:
        return {
            "type": "chat_done",
            **common,
            **status["result"],
            "status": "sent",
            "affinity_score": affinity_score,
        }
    if job.status == "failed" and status["error"]:
        error = status["error"]
        return {
            "type": "chat_error",
            **common,
            "status": "failed",
            "code": error["code"],
            "message": error["message"],
            "retryable": error["retryable"],
            "error_code": error["code"],
            "content": error["message"],
        }
    return None
