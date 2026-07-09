"""LLM worker pool manager."""

from __future__ import annotations

import threading
from typing import Any

from app.config import LLM_WORKER_COUNT
from app.database import SessionLocal
from app.managers.connection_manager import push_chat_result_nowait
from app.managers.queue_manager import chat_queue_manager
from app.services.chat_service import ChatService
from app.chat.types import ChatServiceError


class LLMWorkerManager:
    def __init__(self, worker_count: int = LLM_WORKER_COUNT) -> None:
        self.worker_count = worker_count
        self._threads: list[threading.Thread] = []
        self._stop_event = threading.Event()

    def start(self) -> None:
        if self._threads:
            return
        chat_queue_manager.ensure_group()
        self._stop_event.clear()
        for index in range(self.worker_count):
            thread = threading.Thread(
                target=self._run_worker,
                args=(f"llm-worker-{index + 1}",),
                daemon=True,
                name=f"llm-worker-{index + 1}",
            )
            thread.start()
            self._threads.append(thread)

    def stop(self) -> None:
        self._stop_event.set()
        for thread in self._threads:
            thread.join(timeout=5)
        self._threads.clear()

    def status(self) -> dict[str, Any]:
        return {
            "configured": self.worker_count,
            "running": sum(1 for thread in self._threads if thread.is_alive()),
        }

    def _run_worker(self, consumer: str) -> None:
        while not self._stop_event.is_set():
            entry_id: str | None = None
            should_ack = False
            try:
                item = chat_queue_manager.read_chat(consumer)
                if item is None:
                    continue
                entry_id, payload = item
                self._process_payload(payload)
                should_ack = True
            except Exception as exc:
                print(f"[{consumer}] error: {exc}")
            finally:
                if entry_id is not None and should_ack:
                    try:
                        chat_queue_manager.ack(entry_id)
                    except Exception as exc:
                        print(f"[{consumer}] ack error: {exc}")

    def _process_payload(self, payload: dict[str, Any]) -> None:
        db = SessionLocal()
        try:
            user_id = int(payload["user_id"])
            service = ChatService(db, user_id)
            try:
                result = service.complete_queued_message(payload)
                push_chat_result_nowait(
                    user_id=user_id,
                    session_id=result.session_id,
                    message_id=result.message_id,
                    content=result.reply,
                    message_type=result.message_type,
                    media_url=result.media_url,
                    affinity_score=result.affinity_score,
                    client_message_id=payload.get("client_message_id"),
                )
            except ChatServiceError as exc:
                user_message_id = payload.get("user_message_id")
                if user_message_id:
                    service.mark_message_failed(int(user_message_id))
                push_chat_result_nowait(
                    user_id=user_id,
                    session_id=int(payload["session_id"]),
                    message_id=None,
                    content=exc.detail,
                    message_type="error",
                    media_url=None,
                    affinity_score=payload.get("affinity_score"),
                    client_message_id=payload.get("client_message_id"),
                    error_code=exc.code,
                )
        finally:
            db.close()


llm_worker_manager = LLMWorkerManager()
