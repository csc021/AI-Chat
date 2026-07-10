"""WebSocket chat route."""

from __future__ import annotations

import logging
import time
from typing import Any
from uuid import UUID, uuid4

from fastapi import APIRouter, Query, WebSocket, WebSocketDisconnect
from starlette.concurrency import run_in_threadpool

from app.config import RATE_LIMIT_CHAT_PER_MINUTE, RATE_LIMIT_WS_CONNECT_PER_MINUTE
from app.database import SessionLocal
from app.chat.job_state import fail_job, get_owned_job, persist_queue_id, terminal_event
from app.logging_utils import elapsed_ms, epoch_ms, new_request_id, set_request_id
from app.managers.connection_manager import manager
from app.managers.queue_manager import chat_queue_manager
from app.services.chat_service import ChatService
from app.chat.types import ChatInput, ChatServiceError
from app.infra.redis_client import redis_client
from app.utils.auth import decode_token

router = APIRouter(tags=["WebSocket"])
logger = logging.getLogger("app.ws")
perf_logger = logging.getLogger("app.perf.chat")


@router.websocket("/ws/chat/{chat_session_id}")
async def websocket_endpoint(
    websocket: WebSocket,
    chat_session_id: int,
    token: str = Query(""),
) -> None:
    """Chat over WebSocket.

    Use chat_session_id=0 to create a new session on the first message.
    """
    ws_request_id = new_request_id()
    set_request_id(ws_request_id)
    try:
        logger.info("ws_handshake path=/ws/chat/%s has_query_token=%s", chat_session_id, bool(token))
        user_id = decode_token(token)
    except Exception:
        logger.warning("ws_auth_failed path=/ws/chat/%s", chat_session_id)
        await websocket.accept()
        await websocket.send_json({
            "type": "error",
            "version": 1,
            "code": "AUTH_FAILED",
            "message": "Token 无效或已过期",
            "request_id": ws_request_id,
        })
        await websocket.close(code=1008)
        return

    if _hit_limit(f"rl:ws:{user_id}", RATE_LIMIT_WS_CONNECT_PER_MINUTE):
        await websocket.accept()
        await websocket.send_json({
            "type": "error",
            "version": 1,
            "code": "RATE_LIMITED",
            "message": "WebSocket 连接过于频繁",
            "request_id": ws_request_id,
        })
        await websocket.close(code=1008)
        return

    try:
        await manager.connect(websocket, user_id, chat_session_id)
        logger.info("ws_connected user_id=%s session_id=%s", user_id, chat_session_id)
    except RuntimeError:
        return

    active_session_id = chat_session_id
    try:
        await websocket.send_json({"type": "connected", "version": 1, "session_id": active_session_id})
        while True:
            payload = await websocket.receive_json()
            received_epoch_ms = epoch_ms()
            received_started = time.perf_counter()
            msg_type = payload.get("type")
            if msg_type == "ping":
                await websocket.send_json({"type": "pong", "version": 1, "ts": int(time.time())})
                continue
            if msg_type != "message":
                await websocket.send_json({"type": "error", "version": 1, "code": "BAD_MESSAGE", "message": "不支持的消息类型"})
                continue
            message_request_id = new_request_id()
            set_request_id(message_request_id)
            client_message_id = _normalize_client_message_id(payload.get("client_message_id"))
            if client_message_id is None:
                await websocket.send_json(_chat_error_event(
                    request_id=message_request_id,
                    client_message_id=str(payload.get("client_message_id") or ""),
                    session_id=active_session_id,
                    code="BAD_CLIENT_MESSAGE_ID",
                    message="client_message_id 必须是 UUID",
                ))
                continue
            payload["client_message_id"] = client_message_id
            if _hit_limit(f"rl:chat:{user_id}", RATE_LIMIT_CHAT_PER_MINUTE):
                await websocket.send_json(_chat_error_event(
                    request_id=message_request_id,
                    client_message_id=client_message_id,
                    session_id=active_session_id,
                    code="RATE_LIMITED",
                    message="聊天消息发送过于频繁",
                    retryable=True,
                ))
                continue
            perf_logger.info(
                "chat_perf stage=ws_message_received user_id=%s session_id=%s client_message_id=%s message_type=%s content_len=%s received_at_ms=%s",
                user_id,
                active_session_id,
                payload.get("client_message_id"),
                payload.get("message_type") or "text",
                len(str(payload.get("content") or "")),
                received_epoch_ms,
            )
            new_session_id = await _handle_chat_message(
                websocket,
                user_id,
                active_session_id,
                payload,
                message_request_id,
                received_epoch_ms,
                received_started,
            )
            if new_session_id and new_session_id != active_session_id:
                active_session_id = new_session_id
    except WebSocketDisconnect as exc:
        logger.info(
            "ws_disconnected user_id=%s session_id=%s code=%s reason=%s",
            user_id,
            active_session_id,
            getattr(exc, "code", None),
            getattr(exc, "reason", None),
        )
    except Exception:
        logger.exception("ws_unhandled_exception user_id=%s session_id=%s", user_id, active_session_id)
        try:
            await websocket.send_json({
                "type": "error",
                "version": 1,
                "code": "SERVER_ERROR",
                "message": f"服务内部错误，请反馈错误ID: {ws_request_id}",
                "request_id": ws_request_id,
            })
        except Exception:
            pass
    finally:
        manager.disconnect(user_id, active_session_id, websocket)


async def _handle_chat_message(
    websocket: WebSocket,
    user_id: int,
    chat_session_id: int,
    payload: dict[str, Any],
    request_id: str,
    received_epoch_ms: int,
    received_started: float,
) -> int | None:
    content = str(payload.get("content") or "").strip()
    message_type = str(payload.get("message_type") or "text").strip() or "text"
    media_url = payload.get("media_url")
    persona_id = _as_int(payload.get("persona_id"))
    payload_session_id = (
        _as_int(payload.get("conversation_id"))
        or _as_int(payload.get("session_id"))
        or chat_session_id
    )
    if persona_id is None:
        await websocket.send_json(_chat_error_event(
            request_id=request_id,
            client_message_id=str(payload["client_message_id"]),
            session_id=payload_session_id,
            code="BAD_PERSONA",
            message="缺少 persona_id",
        ))
        return None

    try:
        queue_payload, queued, queue_id, persisted_terminal_event = await run_in_threadpool(
            _build_and_enqueue_chat_message,
            user_id,
            payload_session_id,
            persona_id,
            content,
            message_type,
            str(media_url) if media_url else None,
            payload,
            request_id,
            received_epoch_ms,
        )
    except ChatServiceError as exc:
        logger.warning(
            "ws_chat_service_error user_id=%s session_id=%s persona_id=%s code=%s detail=%s",
            user_id,
            chat_session_id,
            persona_id,
            exc.code,
            exc.detail,
        )
        await websocket.send_json(_chat_error_event(
            request_id=request_id,
            client_message_id=str(payload["client_message_id"]),
            session_id=payload_session_id,
            code=exc.code,
            message=exc.detail,
        ))
        return None
    except Exception:
        logger.exception(
            "ws_chat_internal_error user_id=%s session_id=%s persona_id=%s",
            user_id,
            payload_session_id,
            persona_id,
        )
        await websocket.send_json(_chat_error_event(
            request_id=request_id,
            client_message_id=str(payload["client_message_id"]),
            session_id=payload_session_id,
            code="CHAT_INTERNAL_ERROR",
            message="消息处理失败，请稍后重试",
            retryable=True,
        ))
        return None

    if queue_payload.get("session_created"):
        await websocket.send_json({
            "type": "session",
            "version": 2,
            "request_id": queued.request_id or request_id,
            "client_message_id": queued.client_message_id or queue_payload.get("client_message_id"),
            "session_id": queued.session_id,
        })
    await websocket.send_json({
        "type": "message_ack",
        "version": 2,
        "request_id": queued.request_id or request_id,
        "client_message_id": queued.client_message_id or queue_payload.get("client_message_id"),
        "message_id": queued.user_message_id,
        "user_message_id": queued.user_message_id,
        "session_id": queued.session_id,
        "queue_id": queue_id,
        "status": queued.status,
    })
    if persisted_terminal_event is not None:
        await websocket.send_json(persisted_terminal_event)
    perf_logger.info(
        "chat_perf stage=ws_message_enqueued user_id=%s session_id=%s persona_id=%s client_message_id=%s user_message_id=%s queue_id=%s elapsed_ms=%s prepare_and_enqueue_ms=%s",
        user_id,
        queued.session_id,
        persona_id,
        queue_payload.get("client_message_id"),
        queued.user_message_id,
        queue_id,
        epoch_ms() - received_epoch_ms,
        elapsed_ms(received_started),
    )

    return queued.session_id


def _build_and_enqueue_chat_message(
    user_id: int,
    payload_session_id: int,
    persona_id: int,
    content: str,
    message_type: str,
    media_url: str | None,
    payload: dict[str, Any],
    request_id: str,
    received_epoch_ms: int,
) -> tuple[dict[str, Any], Any, str, dict[str, Any] | None]:
    set_request_id(request_id)
    db = SessionLocal()
    try:
        service = ChatService(db, user_id)
        queue_payload, queued = service.build_queue_payload(ChatInput(
            persona_id=persona_id,
            session_id=payload_session_id if payload_session_id > 0 else None,
            client_message_id=payload.get("client_message_id"),
            message=content,
            message_type=message_type,
            media_url=media_url,
            persona_mode=bool(payload.get("persona_mode", True)),
            roleplay_mode=bool(payload.get("roleplay_mode", False)),
            provider=payload.get("provider"),
            api_key=payload.get("api_key"),
            api_endpoint=payload.get("api_endpoint"),
            model=payload.get("model"),
            request_id=request_id,
        ))
        queue_payload["request_id"] = queued.request_id or request_id
        queue_payload["received_at_ms"] = received_epoch_ms
        queue_payload["prepared_at_ms"] = epoch_ms()
        queue_payload["enqueued_at_ms"] = epoch_ms()
        persisted_terminal_event = None
        if queued.should_enqueue:
            try:
                queue_id = chat_queue_manager.enqueue_chat(queue_payload)
            except Exception:
                logger.exception(
                    "ws_chat_enqueue_failed user_id=%s user_message_id=%s",
                    user_id,
                    queued.user_message_id,
                )
                fail_job(
                    db,
                    queued.user_message_id,
                    code="QUEUE_UNAVAILABLE",
                    message="消息队列暂时不可用",
                    request_id=request_id,
                    user_id=user_id,
                )
                job = get_owned_job(db, user_id, queued.user_message_id)
                queued.status = "failed"
                queue_id = ""
                persisted_terminal_event = terminal_event(db, job) if job else None
            else:
                persist_queue_id(db, queued.user_message_id, queue_id)
                queued.queue_id = queue_id
        else:
            queue_id = queued.queue_id or ""
            job = get_owned_job(db, user_id, queued.user_message_id)
            persisted_terminal_event = terminal_event(db, job) if job else None
        return queue_payload, queued, queue_id, persisted_terminal_event
    finally:
        db.close()


def _hit_limit(key_prefix: str, limit: int) -> bool:
    window = int(time.time() // 60)
    count = redis_client.incr(f"{key_prefix}:{window}", ex=65)
    return count > limit


def _as_int(value: Any) -> int | None:
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _normalize_client_message_id(value: Any) -> str | None:
    if value is None or not str(value).strip():
        return str(uuid4())
    try:
        return str(UUID(str(value).strip()))
    except ValueError:
        return None


def _chat_error_event(
    *,
    request_id: str,
    client_message_id: str,
    session_id: int,
    code: str,
    message: str,
    user_message_id: int | None = None,
    retryable: bool = False,
) -> dict[str, Any]:
    return {
        "type": "chat_error",
        "version": 2,
        "request_id": request_id,
        "client_message_id": client_message_id,
        "session_id": session_id,
        "user_message_id": user_message_id,
        "status": "failed",
        "code": code,
        "message": message,
        "retryable": retryable,
        "error_code": code,
        "content": message,
    }
