"""Redis-backed fixed-window rate limiting."""

from __future__ import annotations

import time
from collections.abc import Callable

from fastapi import Request
from fastapi.responses import JSONResponse, Response
from starlette.middleware.base import BaseHTTPMiddleware

from app.config import (
    RATE_LIMIT_ENABLED,
    RATE_LIMIT_GLOBAL_PER_MINUTE,
    RATE_LIMIT_USER_PER_MINUTE,
)
from app.infra.redis_client import redis_client
from app.logging_utils import new_request_id
from app.utils.auth import decode_token


class RateLimitMiddleware(BaseHTTPMiddleware):
    def __init__(self, app, window_seconds: int = 60) -> None:
        super().__init__(app)
        self.window_seconds = window_seconds

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        if not RATE_LIMIT_ENABLED or request.url.path in {"/", "/health"}:
            return await call_next(request)

        window = int(time.time() // self.window_seconds)
        global_key = f"rl:global:{window}"
        global_count = redis_client.incr(global_key, ex=self.window_seconds + 5)
        if global_count > RATE_LIMIT_GLOBAL_PER_MINUTE:
            return await self._limited(request)

        identity = self._identity(request)
        user_key = f"rl:user:{identity}:{window}"
        user_count = redis_client.incr(user_key, ex=self.window_seconds + 5)
        if user_count > RATE_LIMIT_USER_PER_MINUTE:
            return await self._limited(request)

        return await call_next(request)

    def _identity(self, request: Request) -> str:
        auth = request.headers.get("authorization", "")
        if auth.lower().startswith("bearer "):
            try:
                return f"id:{decode_token(auth.split(' ', 1)[1])}"
            except Exception:
                pass
        host = request.client.host if request.client else "unknown"
        return f"ip:{host}"

    async def _limited(self, request: Request) -> JSONResponse:
        message = "请求过于频繁，请稍后再试"
        if request.url.path == "/chat/send":
            try:
                body = await request.json()
            except Exception:
                body = {}
            request_id = request.headers.get("X-Request-ID") or new_request_id()
            client_message_id = body.get("client_message_id") if isinstance(body, dict) else None
            session_id = body.get("session_id") if isinstance(body, dict) else None
            content = {
                "type": "chat_error",
                "version": 2,
                "request_id": request_id,
                "client_message_id": client_message_id,
                "session_id": session_id,
                "user_message_id": None,
                "status": "failed",
                "code": "RATE_LIMITED",
                "message": message,
                "retryable": True,
                "error_code": "RATE_LIMITED",
                "content": message,
                "detail": message,
            }
        else:
            content = {"detail": message}
        return JSONResponse(
            status_code=429,
            content=content,
            headers={"Retry-After": str(self.window_seconds)},
        )
