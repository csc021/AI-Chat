"""WebSocket connection manager."""

from __future__ import annotations

import asyncio
import logging
from time import perf_counter
from concurrent.futures import Future
from typing import Any

from fastapi import WebSocket

from app.config import WS_MAX_CONNECTIONS_PER_USER

logger = logging.getLogger("app.ws.connection")


class ConnectionManager:
    """Tracks one app-level WebSocket connection per user."""

    def __init__(self) -> None:
        self._active: dict[int, WebSocket] = {}
        self._loop: asyncio.AbstractEventLoop | None = None

    async def connect(self, websocket: WebSocket, user_id: int, session_id: int) -> None:
        self._loop = asyncio.get_running_loop()
        if WS_MAX_CONNECTIONS_PER_USER < 1:
            await websocket.accept()
            await websocket.send_json({
                "type": "error",
                "code": "CONNECTION_LIMIT",
                "message": "当前用户 WebSocket 连接数已达上限",
            })
            await websocket.close(code=1008)
            raise RuntimeError("connection limit exceeded")

        old = self._active.get(user_id)
        if old is not None:
            try:
                await old.send_json({
                    "type": "error",
                    "code": "REPLACED",
                    "message": "该账号已在新连接中打开",
                })
                await old.close(code=1000)
            except Exception:
                pass

        await websocket.accept()
        self._active[user_id] = websocket
        logger.info(
            "ws_connection_registered user_id=%s session_id=%s total=%s",
            user_id,
            session_id,
            len(self._active),
        )

    def disconnect(self, user_id: int, session_id: int, websocket: WebSocket | None = None) -> None:
        current = self._active.get(user_id)
        if websocket is None or current is websocket:
            self._active.pop(user_id, None)
            logger.info(
                "ws_connection_removed user_id=%s session_id=%s total=%s",
                user_id,
                session_id,
                len(self._active),
            )

    async def rebind_session(
        self,
        user_id: int,
        old_session_id: int,
        new_session_id: int,
        websocket: WebSocket,
    ) -> None:
        """Kept for compatibility; app-level sockets are keyed only by user."""
        if self._active.get(user_id) is websocket:
            self._active[user_id] = websocket

    async def send_personal(self, message: dict[str, Any], user_id: int, session_id: int) -> bool:
        websocket = self._active.get(user_id)
        if websocket is None:
            logger.info(
                "ws_push_skipped_no_connection user_id=%s session_id=%s type=%s",
                user_id,
                session_id,
                message.get("type"),
            )
            return False
        try:
            started = perf_counter()
            await websocket.send_json(message)
            logger.info(
                "ws_push_delivered user_id=%s session_id=%s type=%s message_id=%s send_ms=%s content_len=%s",
                user_id,
                session_id,
                message.get("type"),
                message.get("message_id"),
                int((perf_counter() - started) * 1000),
                len(str(message.get("content") or "")),
            )
            return True
        except Exception as exc:
            logger.exception(
                "ws_push_failed user_id=%s session_id=%s type=%s message_id=%s error_type=%s error=%s",
                user_id,
                session_id,
                message.get("type"),
                message.get("message_id"),
                type(exc).__name__,
                exc,
            )
            self.disconnect(user_id, session_id, websocket)
            return False

    async def broadcast_to_user(self, user_id: int, message: dict[str, Any]) -> int:
        """Push a message to the user's app-level socket. Returns count delivered."""
        return 1 if await self.send_personal(message, user_id, 0) else 0

    def get_active_connections(self) -> dict[str, Any]:
        return {
            "total": len(self._active),
            "users": {str(user_id): ["app"] for user_id in self._active},
        }


manager = ConnectionManager()


async def push_active_message(
    user_id: int,
    msg_id: int,
    persona_id: int,
    content: str,
    trigger_type: str,
    session_id: int | None = None,
    chat_message_id: int | None = None,
) -> int:
    """Push an active message event to all connected sessions of a user."""
    return await manager.broadcast_to_user(user_id, {
        "type": "active_message",
        "version": 1,
        "message_id": msg_id,
        "persona_id": persona_id,
        "content": content,
        "trigger_type": trigger_type,
        "session_id": session_id,
        "chat_message_id": chat_message_id,
    })


async def push_chat_result(
    user_id: int,
    session_id: int,
    message_id: int | None,
    content: str,
    message_type: str,
    media_url: str | None,
    affinity_score: int | None,
    client_message_id: str | None = None,
    error_code: str | None = None,
    request_id: str | None = None,
    user_message_id: int | None = None,
    retryable: bool = False,
) -> int:
    """Push an async chat result to the user's app-level socket."""
    event_type = "chat_error" if error_code else "chat_done"
    event = {
        "type": event_type,
        "version": 2,
        "request_id": request_id,
        "session_id": session_id,
        "message_id": message_id,
        "user_message_id": user_message_id,
        "client_message_id": client_message_id,
        "content": content,
        "message_type": message_type,
        "media_url": media_url,
        "affinity_score": affinity_score,
        "error_code": error_code,
        "status": "failed" if error_code else "sent",
    }
    if error_code:
        event.update({
            "code": error_code,
            "message": content,
            "retryable": retryable,
        })
    return await manager.broadcast_to_user(user_id, event)


async def push_transfer_update(
    user_id: int,
    session_id: int,
    message_id: int,
    content: str,
) -> int:
    """Push the authoritative persisted transfer state to the client."""
    return await manager.broadcast_to_user(user_id, {
        "type": "transfer_updated",
        "version": 1,
        "session_id": session_id,
        "message_id": message_id,
        "content": content,
    })


def push_active_message_nowait(
    user_id: int,
    msg_id: int,
    persona_id: int,
    content: str,
    trigger_type: str,
    session_id: int | None = None,
    chat_message_id: int | None = None,
) -> None:
    """Submit active-message push to the WebSocket loop from sync worker code."""
    _submit_push_coroutine(
        push_active_message(
            user_id,
            msg_id,
            persona_id,
            content,
            trigger_type,
            session_id,
            chat_message_id,
        ),
        event_type="active_message",
        user_id=user_id,
        message_id=msg_id,
    )


def push_transfer_update_nowait(
    user_id: int,
    session_id: int,
    message_id: int,
    content: str,
) -> None:
    _submit_push_coroutine(
        push_transfer_update(user_id, session_id, message_id, content),
        event_type="transfer_updated",
        user_id=user_id,
        message_id=message_id,
    )


def _submit_push_coroutine(
    coro: Any,
    *,
    event_type: str,
    user_id: int,
    message_id: int | None,
) -> None:
    loop = manager._loop
    if loop and loop.is_running():
        try:
            future = asyncio.run_coroutine_threadsafe(coro, loop)
        except Exception:
            coro.close()
            logger.exception(
                "ws_push_submit_failed user_id=%s type=%s message_id=%s",
                user_id,
                event_type,
                message_id,
            )
            return
        future.add_done_callback(
            lambda done: _log_push_future(done, event_type=event_type, user_id=user_id, message_id=message_id)
        )
        return
    try:
        running_loop = asyncio.get_running_loop()
        task = running_loop.create_task(coro)
        task.add_done_callback(
            lambda done: _log_push_task(done, event_type=event_type, user_id=user_id, message_id=message_id)
        )
    except RuntimeError:
        try:
            delivered = asyncio.run(coro)
            logger.info(
                "ws_push_completed_without_app_loop user_id=%s type=%s message_id=%s delivered=%s",
                user_id,
                event_type,
                message_id,
                delivered,
            )
        except Exception:
            logger.exception(
                "ws_push_failed_without_app_loop user_id=%s type=%s message_id=%s",
                user_id,
                event_type,
                message_id,
            )


def _log_push_future(
    future: Future,
    *,
    event_type: str,
    user_id: int,
    message_id: int | None,
) -> None:
    try:
        delivered = future.result()
        logger.info(
            "ws_push_completed user_id=%s type=%s message_id=%s delivered=%s",
            user_id,
            event_type,
            message_id,
            delivered,
        )
    except Exception:
        logger.exception(
            "ws_push_callback_failed user_id=%s type=%s message_id=%s",
            user_id,
            event_type,
            message_id,
        )


def _log_push_task(
    task: asyncio.Task,
    *,
    event_type: str,
    user_id: int,
    message_id: int | None,
) -> None:
    try:
        delivered = task.result()
        logger.info(
            "ws_push_completed user_id=%s type=%s message_id=%s delivered=%s",
            user_id,
            event_type,
            message_id,
            delivered,
        )
    except Exception:
        logger.exception(
            "ws_push_callback_failed user_id=%s type=%s message_id=%s",
            user_id,
            event_type,
            message_id,
        )


def push_chat_result_nowait(
    user_id: int,
    session_id: int,
    message_id: int | None,
    content: str,
    message_type: str,
    media_url: str | None,
    affinity_score: int | None,
    client_message_id: str | None = None,
    error_code: str | None = None,
    request_id: str | None = None,
    user_message_id: int | None = None,
    retryable: bool = False,
) -> None:
    """Submit async chat result push to the WebSocket loop from worker code."""
    _submit_push_coroutine(
        push_chat_result(
            user_id=user_id,
            session_id=session_id,
            message_id=message_id,
            content=content,
            message_type=message_type,
            media_url=media_url,
            affinity_score=affinity_score,
            client_message_id=client_message_id,
            error_code=error_code,
            request_id=request_id,
            user_message_id=user_message_id,
            retryable=retryable,
        ),
        event_type="chat_error" if error_code else "chat_done",
        user_id=user_id,
        message_id=message_id,
    )
