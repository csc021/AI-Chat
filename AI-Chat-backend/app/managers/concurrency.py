"""In-process concurrency guards for expensive model calls."""

from __future__ import annotations

from contextlib import contextmanager
import threading
from collections.abc import Iterator

from app.config import (
    LLM_MAX_CONCURRENT_PER_USER,
    LLM_MAX_CONCURRENT_REQUESTS,
    LLM_QUEUE_TIMEOUT_SECONDS,
)


class LLMConcurrencyError(Exception):
    def __init__(self, message: str = "当前聊天请求较多，请稍后再试") -> None:
        super().__init__(message)
        self.message = message
        self.code = "LLM_BUSY"


_global_semaphore = (
    threading.BoundedSemaphore(LLM_MAX_CONCURRENT_REQUESTS)
    if LLM_MAX_CONCURRENT_REQUESTS > 0
    else None
)
_user_semaphores: dict[int, threading.BoundedSemaphore] = {}
_user_lock = threading.Lock()


def _user_semaphore(user_id: int) -> threading.BoundedSemaphore | None:
    if LLM_MAX_CONCURRENT_PER_USER <= 0:
        return None
    with _user_lock:
        semaphore = _user_semaphores.get(user_id)
        if semaphore is None:
            semaphore = threading.BoundedSemaphore(LLM_MAX_CONCURRENT_PER_USER)
            _user_semaphores[user_id] = semaphore
        return semaphore


@contextmanager
def acquire_llm_slot(user_id: int) -> Iterator[None]:
    """Limit global and per-user concurrent LLM calls.

    This keeps one user or a pressure test from occupying all model-call slots
    and making other online users wait behind long upstream requests.
    """
    acquired_global = False
    acquired_user = False
    user_semaphore = _user_semaphore(user_id)
    timeout = max(0.0, LLM_QUEUE_TIMEOUT_SECONDS)
    try:
        if _global_semaphore is not None:
            acquired_global = _global_semaphore.acquire(timeout=timeout)
            if not acquired_global:
                raise LLMConcurrencyError()
        if user_semaphore is not None:
            acquired_user = user_semaphore.acquire(timeout=timeout)
            if not acquired_user:
                raise LLMConcurrencyError("你上一条消息还在处理中，请稍等一下")
        yield
    finally:
        if acquired_user and user_semaphore is not None:
            user_semaphore.release()
        if acquired_global and _global_semaphore is not None:
            _global_semaphore.release()
