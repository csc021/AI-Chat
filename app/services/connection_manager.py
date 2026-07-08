"""WebSocket connection manager."""

from __future__ import annotations

import asyncio
from typing import Any

from fastapi import WebSocket

from app.config import WS_MAX_CONNECTIONS_PER_USER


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

    def disconnect(self, user_id: int, session_id: int, websocket: WebSocket | None = None) -> None:
        current = self._active.get(user_id)
        if websocket is None or current is websocket:
            self._active.pop(user_id, None)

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
            return False
        try:
            await websocket.send_json(message)
            return True
        except Exception:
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


async def push_active_message(user_id: int, msg_id: int, persona_id: int,
                              content: str, trigger_type: str) -> int:
    """Push an active message event to all connected sessions of a user."""
    return await manager.broadcast_to_user(user_id, {
        "type": "active_message",
        "version": 1,
        "message_id": msg_id,
        "persona_id": persona_id,
        "content": content,
        "trigger_type": trigger_type,
    })


def push_active_message_nowait(user_id: int, msg_id: int, persona_id: int,
                               content: str, trigger_type: str) -> None:
    """Submit active-message push to the WebSocket loop from sync worker code."""
    coro = push_active_message(user_id, msg_id, persona_id, content, trigger_type)
    loop = manager._loop
    if loop and loop.is_running():
        asyncio.run_coroutine_threadsafe(coro, loop)
        return
    try:
        running_loop = asyncio.get_running_loop()
        running_loop.create_task(coro)
    except RuntimeError:
        try:
            asyncio.run(coro)
        except Exception:
            pass
