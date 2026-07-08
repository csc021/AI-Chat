"""WebSocket chat route."""

from __future__ import annotations

import asyncio
import logging
import queue
import threading
import time
from typing import Any

from fastapi import APIRouter, Query, WebSocket, WebSocketDisconnect
from sqlalchemy.orm import Session

from app.config import RATE_LIMIT_CHAT_PER_MINUTE, RATE_LIMIT_WS_CONNECT_PER_MINUTE
from app.database import SessionLocal
from app.logging_utils import new_request_id, set_request_id
from app.services.chat_service import ChatInput, ChatService, ChatServiceError, PreparedChat
from app.services.connection_manager import manager
from app.services.redis_client import redis_client
from app.utils.auth import decode_token

router = APIRouter(tags=["WebSocket"])
logger = logging.getLogger("app.ws")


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

    db = SessionLocal()
    route_session_id = chat_session_id
    active_session_id = chat_session_id
    try:
        await websocket.send_json({"type": "connected", "version": 1, "session_id": active_session_id})
        while True:
            payload = await websocket.receive_json()
            msg_type = payload.get("type")
            if msg_type == "ping":
                await websocket.send_json({"type": "pong", "version": 1, "ts": int(time.time())})
                continue
            if msg_type != "message":
                await websocket.send_json({"type": "error", "version": 1, "code": "BAD_MESSAGE", "message": "不支持的消息类型"})
                continue
            if _hit_limit(f"rl:chat:{user_id}", RATE_LIMIT_CHAT_PER_MINUTE):
                await websocket.send_json({"type": "error", "version": 1, "code": "RATE_LIMITED", "message": "聊天消息发送过于频繁"})
                continue

            new_session_id = await _handle_chat_message(
                db,
                websocket,
                user_id,
                route_session_id,
                payload,
                ws_request_id,
            )
            if new_session_id and new_session_id != active_session_id:
                active_session_id = new_session_id
    except WebSocketDisconnect:
        pass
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
        manager.disconnect(user_id, route_session_id, websocket)
        db.close()


async def _handle_chat_message(
    db: Session,
    websocket: WebSocket,
    user_id: int,
    chat_session_id: int,
    payload: dict[str, Any],
    request_id: str,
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
        await websocket.send_json({
            "type": "error",
            "version": 1,
            "code": "BAD_PERSONA",
            "message": "缺少 persona_id",
            "request_id": request_id,
        })
        return None

    service = ChatService(db, user_id)
    try:
        prepared = service.prepare_user_message(ChatInput(
            persona_id=persona_id,
            session_id=payload_session_id if payload_session_id > 0 else None,
            client_message_id=payload.get("client_message_id"),
            message=content,
            message_type=message_type,
            media_url=str(media_url) if media_url else None,
            persona_mode=bool(payload.get("persona_mode", True)),
            roleplay_mode=bool(payload.get("roleplay_mode", False)),
            provider=payload.get("provider"),
            api_key=payload.get("api_key"),
            api_endpoint=payload.get("api_endpoint"),
            model=payload.get("model"),
        ))
    except ChatServiceError as exc:
        logger.warning(
            "ws_chat_service_error user_id=%s session_id=%s persona_id=%s code=%s detail=%s",
            user_id,
            chat_session_id,
            persona_id,
            exc.code,
            exc.detail,
        )
        await websocket.send_json({
            "type": "error",
            "version": 1,
            "code": exc.code,
            "message": exc.detail,
            "request_id": request_id,
        })
        return None

    if prepared.session_created:
        await websocket.send_json({"type": "session", "version": 1, "session_id": prepared.session.id})
    await websocket.send_json({
        "type": "message_ack",
        "version": 1,
        "client_message_id": prepared.user_message.client_message_id,
        "message_id": prepared.user_message.id,
        "session_id": prepared.session.id,
    })

    await _stream_llm_reply(
        websocket=websocket,
        service=service,
        prepared=prepared,
        request_id=request_id,
    )
    return prepared.session.id


async def _stream_llm_reply(
    websocket: WebSocket,
    service: ChatService,
    prepared: PreparedChat,
    request_id: str,
) -> None:
    full_reply: list[str] = []
    chunks: queue.Queue[tuple[str, Any]] = queue.Queue()

    def worker() -> None:
        try:
            for delta in service.stream_reply(prepared):
                full_reply.append(delta)
                chunks.put(("chunk", delta))
            chunks.put(("done", None))
        except Exception as exc:
            logger.exception(
                "ws_stream_reply_failed user_id=%s session_id=%s persona_id=%s provider=%s model=%s",
                service.user_id,
                prepared.session.id,
                prepared.persona.id,
                prepared.provider,
                prepared.model,
            )
            chunks.put(("error", str(exc)))

    thread = threading.Thread(target=worker, daemon=True)
    thread.start()

    index = 0
    connected = True
    error_message: str | None = None
    while True:
        kind, data = await asyncio.to_thread(chunks.get)
        if kind == "chunk":
            if connected:
                try:
                    await websocket.send_json({"type": "chunk", "version": 1, "delta": data, "index": index})
                except Exception:
                    connected = False
            index += 1
        elif kind == "error":
            error_message = str(data)
            if connected:
                try:
                    await websocket.send_json({
                        "type": "error",
                        "version": 1,
                        "code": "SERVER_ERROR",
                        "message": f"{error_message}（错误ID: {request_id}）",
                        "request_id": request_id,
                    })
                except Exception:
                    connected = False
            break
        elif kind == "done":
            break

    await asyncio.to_thread(thread.join)
    try:
        message_id, content, message_type, media_url = service.save_assistant_reply(prepared, "".join(full_reply))
    except Exception:
        logger.exception(
            "ws_save_assistant_reply_failed user_id=%s session_id=%s persona_id=%s",
            service.user_id,
            prepared.session.id,
            prepared.persona.id,
        )
        if connected:
            try:
                await websocket.send_json({
                    "type": "error",
                    "version": 1,
                    "code": "SERVER_ERROR",
                    "message": f"保存回复失败，请反馈错误ID: {request_id}",
                    "request_id": request_id,
                })
            except Exception:
                pass
        return
    if connected and error_message is None:
        try:
            await websocket.send_json({
                "type": "done",
                "version": 1,
                "message_id": message_id,
                "session_id": prepared.session.id,
                "content": content,
                "message_type": message_type,
                "media_url": media_url,
                "total_chunks": index,
                "affinity_score": prepared.affinity_score,
            })
        except Exception:
            pass


def _hit_limit(key_prefix: str, limit: int) -> bool:
    window = int(time.time() // 60)
    count = redis_client.incr(f"{key_prefix}:{window}", ex=65)
    return count > limit


def _as_int(value: Any) -> int | None:
    try:
        return int(value)
    except (TypeError, ValueError):
        return None
