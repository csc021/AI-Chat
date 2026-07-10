"""LLM worker pool manager."""

from __future__ import annotations

import threading
import logging
from datetime import timedelta
from time import perf_counter
from typing import Any

from app.config import (
    LLM_QUEUE_MAX_ATTEMPTS,
    LLM_QUEUE_ORPHAN_AGE_SECONDS,
    LLM_QUEUE_ORPHAN_BATCH_SIZE,
    LLM_QUEUE_RECOVERY_INTERVAL_SECONDS,
    LLM_WORKER_COUNT,
)
from app.database import SessionLocal
from app.logging_utils import elapsed_ms, new_request_id, set_request_id
from app.managers.connection_manager import push_chat_result_nowait, push_transfer_update_nowait
from app.managers.queue_manager import QueueCredentialError, chat_queue_manager
from app.models.models import ChatSession, Message
from app.services.chat_service import ChatService
from app.chat.types import ChatServiceError
from app.chat.job_state import (
    fail_job,
    record_delivery,
    terminal_event,
    utcnow,
)
from app.llm.gateway import LLMGatewayError

logger = logging.getLogger("app.worker.llm")
perf_logger = logging.getLogger("app.perf.chat")


class LLMWorkerManager:
    def __init__(self, worker_count: int = LLM_WORKER_COUNT) -> None:
        self.worker_count = worker_count
        self._threads: list[threading.Thread] = []
        self._recovery_thread: threading.Thread | None = None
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
        self._recovery_thread = threading.Thread(
            target=self._run_orphan_recovery,
            daemon=True,
            name="llm-queue-recovery",
        )
        self._recovery_thread.start()

    def stop(self) -> None:
        self._stop_event.set()
        for thread in self._threads:
            thread.join(timeout=5)
        self._threads.clear()
        if self._recovery_thread is not None:
            self._recovery_thread.join(timeout=5)
            self._recovery_thread = None

    def status(self) -> dict[str, Any]:
        return {
            "configured": self.worker_count,
            "running": sum(1 for thread in self._threads if thread.is_alive()),
            "recovery_running": bool(self._recovery_thread and self._recovery_thread.is_alive()),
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
                should_ack = self._process_payload(payload, consumer, entry_id)
            except Exception as exc:
                logger.exception("llm_worker_error consumer=%s entry_id=%s error=%s", consumer, entry_id, exc)
            finally:
                if entry_id is not None and should_ack:
                    try:
                        chat_queue_manager.ack(entry_id)
                    except Exception as exc:
                        logger.exception("llm_worker_ack_error consumer=%s entry_id=%s error=%s", consumer, entry_id, exc)

    def _process_payload(self, payload: dict[str, Any], consumer: str, entry_id: str) -> bool:
        request_id = str(payload.get("request_id") or new_request_id())
        set_request_id(request_id)
        started = perf_counter()
        db = SessionLocal()
        try:
            user_id = int(payload["user_id"])
            user_message_id = int(payload["user_message_id"])
            job = record_delivery(db, user_message_id, request_id, user_id=user_id)
            if job is None:
                logger.warning("llm_worker_job_missing entry_id=%s user_message_id=%s", entry_id, user_message_id)
                return True
            if job.status in {"sent", "failed"}:
                self._push_terminal_job(db, user_id, job)
                return True
            delivery_count = max(
                int(payload.get("_queue_delivery_count") or 1),
                int(job.attempt_count or 1),
            )
            if delivery_count > LLM_QUEUE_MAX_ATTEMPTS:
                fail_job(
                    db,
                    user_message_id,
                    code="QUEUE_RETRY_EXHAUSTED",
                    message="消息处理重试次数已用尽",
                    request_id=request_id,
                    user_id=user_id,
                )
                chat_queue_manager.dead_letter(entry_id, payload, "QUEUE_RETRY_EXHAUSTED")
                refreshed = db.query(Message).filter(Message.id == user_message_id).first()
                if refreshed is not None:
                    self._push_terminal_job(db, user_id, refreshed)
                return True
            perf_logger.info(
                "chat_perf stage=worker_payload_received consumer=%s entry_id=%s user_id=%s session_id=%s user_message_id=%s client_message_id=%s",
                consumer,
                entry_id,
                user_id,
                payload.get("session_id"),
                payload.get("user_message_id"),
                payload.get("client_message_id"),
            )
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
                    client_message_id=result.client_message_id or payload.get("client_message_id"),
                    request_id=result.request_id or request_id,
                    user_message_id=result.user_message_id or user_message_id,
                )
                if result.transfer_update_message_id and result.transfer_update_content:
                    push_transfer_update_nowait(
                        user_id=user_id,
                        session_id=result.session_id,
                        message_id=result.transfer_update_message_id,
                        content=result.transfer_update_content,
                    )
                perf_logger.info(
                    "chat_perf stage=worker_push_submitted consumer=%s entry_id=%s user_id=%s session_id=%s message_id=%s total_ms=%s",
                    consumer,
                    entry_id,
                    user_id,
                    result.session_id,
                    result.message_id,
                    elapsed_ms(started),
                )
                return True
            except QueueCredentialError as exc:
                return self._persist_and_push_failure(
                    db, user_id, payload, request_id, "LLM_AUTH_FAILED", str(exc),
                    expected_processing_token=_service_processing_token(service),
                )
            except ChatServiceError as exc:
                return self._persist_and_push_failure(
                    db, user_id, payload, request_id, exc.code, _public_error_message(exc.code, exc.detail),
                    expected_processing_token=_service_processing_token(service),
                )
            except LLMGatewayError as exc:
                return self._persist_and_push_failure(
                    db, user_id, payload, request_id, exc.code, _public_error_message(exc.code, exc.message),
                    expected_processing_token=_service_processing_token(service),
                )
            except Exception:
                logger.exception(
                    "llm_worker_processing_failed consumer=%s entry_id=%s user_id=%s user_message_id=%s",
                    consumer,
                    entry_id,
                    user_id,
                    user_message_id,
                )
                return self._persist_and_push_failure(
                    db, user_id, payload, request_id, "CHAT_INTERNAL_ERROR", "消息处理失败，请稍后重试",
                    expected_processing_token=_service_processing_token(service),
                )
        finally:
            db.close()

    def _persist_and_push_failure(
        self,
        db: Any,
        user_id: int,
        payload: dict[str, Any],
        request_id: str,
        code: str,
        message: str,
        expected_processing_token: str | None = None,
    ) -> bool:
        user_message_id = int(payload["user_message_id"])
        logger.error(
            "llm_worker_terminal_failure user_id=%s session_id=%s user_message_id=%s code=%s",
            user_id,
            payload.get("session_id"),
            user_message_id,
            code,
        )
        updated = fail_job(
            db,
            user_message_id,
            code=code,
            message=message,
            request_id=request_id,
            expected_processing_token=expected_processing_token,
            user_id=user_id,
        )
        job = db.query(Message).filter(Message.id == user_message_id).first()
        if job is not None and job.status in {"sent", "failed"}:
            self._push_terminal_job(db, user_id, job)
            return True
        return updated

    @staticmethod
    def _push_terminal_job(db: Any, user_id: int, job: Message) -> None:
        event = terminal_event(db, job)
        if event is None:
            return
        if event["type"] == "chat_error":
            push_chat_result_nowait(
                user_id=user_id,
                session_id=job.session_id,
                message_id=None,
                content=event["message"],
                message_type="error",
                media_url=None,
                affinity_score=None,
                client_message_id=job.client_message_id,
                error_code=event["code"],
                request_id=job.request_id,
                user_message_id=job.id,
                retryable=bool(event["retryable"]),
            )
            return
        result = event
        push_chat_result_nowait(
            user_id=user_id,
            session_id=job.session_id,
            message_id=result["message_id"],
            content=result["content"],
            message_type=result["message_type"],
            media_url=result["media_url"],
            affinity_score=result.get("affinity_score"),
            client_message_id=job.client_message_id,
            request_id=job.request_id,
            user_message_id=job.id,
        )

    def _run_orphan_recovery(self) -> None:
        while not self._stop_event.wait(LLM_QUEUE_RECOVERY_INTERVAL_SECONDS):
            db = SessionLocal()
            try:
                cutoff = utcnow() - timedelta(seconds=LLM_QUEUE_ORPHAN_AGE_SECONDS)
                jobs = (
                    db.query(Message)
                    .join(ChatSession, Message.session_id == ChatSession.id)
                    .filter(
                        Message.role == "user",
                        Message.status == "queued",
                        Message.updated_at < cutoff,
                    )
                    .order_by(Message.id)
                    .limit(LLM_QUEUE_ORPHAN_BATCH_SIZE)
                    .all()
                )
                for job in jobs:
                    session = db.query(ChatSession).filter(ChatSession.id == job.session_id).first()
                    if session is None or job.user_id is None:
                        continue
                    payload = {
                        "user_id": job.user_id,
                        "session_id": job.session_id,
                        "session_created": False,
                        "persona_id": session.persona_id,
                        "user_message_id": job.id,
                        "client_message_id": job.client_message_id,
                        "request_id": job.request_id,
                        "provider": job.provider,
                        "model": job.model,
                        "persona_mode": job.persona_mode,
                        "roleplay_mode": job.roleplay_mode,
                        "message_type": job.message_type,
                        "media_url": job.media_url,
                        "api_config_encrypted": job.api_config_encrypted,
                    }
                    queue_id, created = chat_queue_manager.enqueue_chat_with_status(payload)
                    db.query(Message).filter(
                        Message.id == job.id,
                        Message.status == "queued",
                    ).update(
                        {Message.queue_id: queue_id, Message.updated_at: utcnow()},
                        synchronize_session=False,
                    )
                    db.commit()
                    logger.info(
                        "llm_queue_orphan_reconciled user_message_id=%s queue_id=%s created=%s",
                        job.id,
                        queue_id,
                        created,
                    )
            except Exception:
                db.rollback()
                logger.exception("llm_queue_orphan_recovery_failed")
            finally:
                db.close()


def _public_error_message(code: str, fallback: str) -> str:
    messages = {
        "LLM_AUTH_FAILED": "模型认证失败，请检查 API 配置",
        "LLM_TIMEOUT": "模型请求超时，请稍后重试",
        "LLM_RATE_LIMITED": "模型服务繁忙，请稍后重试",
        "LLM_CONNECTION_FAILED": "无法连接模型服务，请稍后重试",
        "LLM_PROVIDER_ERROR": "模型服务暂时不可用",
        "LLM_EMPTY_RESPONSE": "模型未返回有效内容",
        "LLM_FAILED": "模型调用失败，请稍后重试",
        "CHAT_INTERNAL_ERROR": "消息处理失败，请稍后重试",
    }
    return messages.get(code, fallback)


def _service_processing_token(service: ChatService) -> str | None:
    return getattr(service, "processing_token", None) or getattr(
        service,
        "current_processing_token",
        None,
    )


llm_worker_manager = LLMWorkerManager()
