"""Chat orchestration shared by HTTP and WebSocket routes."""

from __future__ import annotations

import json
import hmac
import logging
import re
from datetime import timedelta
from pathlib import Path
from time import perf_counter
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import and_, or_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.config import LLM_QUEUE_VISIBILITY_TIMEOUT_SECONDS
from app.models.models import ChatSession, Message, Persona
from app.chat.job_state import fail_job, get_job_by_client_message_id, utcnow
from app.chat.llm_log import log_llm_request
from app.chat.queue_payload import build_chat_queue_payload
from app.chat.reply_cleaner import clean_chat_mode_reply
from app.chat.request_fingerprint import (
    build_request_fingerprint,
    fingerprints_match,
    normalized_config_values,
)
from app.chat.types import (
    ChatInput,
    ChatResult,
    ChatServiceError,
    PreparedChat,
    QueuedChatResult,
)
from app.managers.concurrency import LLMConcurrencyError, acquire_llm_slot
from app.services.conversation_summary import ConversationSummaryService
from app.domain.assistant_action import (
    AssistantAction,
    AssistantActionError,
    AssistantActionKind,
    detect_requested_action,
    parse_assistant_action,
)
from app.domain.content_filter import filter_content
from app.image.gateway import ImageGateway, ImageGatewayError
from app.infra.chat_media import ChatMediaError, resolve_chat_media
from app.llm.gateway import LLMGateway, LLMGatewayError
from app.logging_utils import get_request_id, new_request_id
from app.domain.memory_affinity import (
    adjust_affinity,
    affinity_instruction,
    extract_memory_events,
    build_reminder_message,
    memory_context,
    parse_delay_seconds,
    schedule_delayed_message,
)
from app.services.memory_service import MemoryService
from app.services.capability_router import CapabilityRouter
from app.services.context_builder import ContextBuilder
from app.domain.prompt_engine import build_chat_messages
from app.domain.sticker_service import resolve_sticker_reply
from app.tts.gateway import TTSGateway, TTSGatewayError
from app.tts.providers import resolve_voice_id
from app.utils.credential_envelope import (
    CredentialEnvelopeError,
    decrypt_api_config,
    encrypt_api_config,
)

perf_logger = logging.getLogger("app.perf.chat")
logger = logging.getLogger("app.chat.service")


_AI_TRANSFER_PATTERN = re.compile(
    r"\[\[TRANSFER\s+amount=(?P<amount>\d{1,8}(?:\.\d{1,2})?)(?:\s+note=(?P<note>[^\]]{0,80}))?\]\]"
)
_AI_TRANSFER_TEXT_PATTERN = re.compile(
    r"(?:【转账】|\[转账\]|转账[:：])\s*(?:¥|￥)?(?P<amount>\d{1,8}(?:\.\d{1,2})?)\s*(?:[|｜,，\s]+(?P<note>.{0,80}))?"
)
_AI_VOICE_PATTERN = re.compile(r"\[\[VOICE\s+(?P<body>[^\]]{1,360})\]\]")
_AI_TRANSFER_ACCEPT_PATTERN = re.compile(r"\[\[TRANSFER_ACCEPT\]\]")


class ChatService:
    def __init__(self, db: Session, user_id: int) -> None:
        self.db = db
        self.user_id = user_id
        self.llm_gateway = LLMGateway()
        self.capability_router = CapabilityRouter(self.llm_gateway)
        self.context_builder = ContextBuilder()
        self.tts_gateway = TTSGateway()
        self.image_gateway = ImageGateway()
        self.memory_service = MemoryService(db)
        self.summary_service = ConversationSummaryService(db)
        self.processing_token: str | None = None

    def prepare_user_message(self, data: ChatInput) -> PreparedChat:
        started = perf_counter()
        content = data.message.strip()
        client_message_id = self._normalize_client_message_id(data.client_message_id)
        data.client_message_id = client_message_id
        request_id = (data.request_id or get_request_id() or new_request_id()).strip()
        if request_id == "-":
            request_id = new_request_id()
        data.request_id = request_id

        if data.message_type not in {"text", "image", "voice", "video", "transfer"}:
            raise ChatServiceError(400, "不支持的消息类型", "BAD_MESSAGE_TYPE")
        is_image_message = data.message_type == "image" and bool(data.media_url)
        is_voice_message = data.message_type == "voice" and bool(data.media_url)
        is_video_message = data.message_type == "video" and bool(data.media_url)
        if not content and not is_image_message and not is_voice_message and not is_video_message:
            raise ChatServiceError(400, "消息内容不能为空", "EMPTY_MESSAGE")
        request_fingerprint = build_request_fingerprint(data, content)

        existing = get_job_by_client_message_id(self.db, self.user_id, client_message_id)
        if existing is not None:
            return self._duplicate_prepared(existing, data, content, request_fingerprint)

        try:
            provider, client, model = self.llm_gateway.resolve_provider(
                data.provider,
                data.api_key,
                data.api_endpoint,
                data.model,
            )
        except LLMGatewayError as exc:
            raise ChatServiceError(400, exc.message, exc.code) from exc
        try:
            api_config_encrypted = encrypt_api_config(
                provider=provider,
                api_key=data.api_key,
                endpoint=data.api_endpoint,
                model=model,
            )
        except CredentialEnvelopeError as exc:
            raise ChatServiceError(400, str(exc), "LLM_AUTH_FAILED") from exc

        if is_image_message or is_voice_message:
            try:
                resolve_chat_media(self.user_id, data.message_type, data.media_url or "")
            except ChatMediaError as exc:
                raise ChatServiceError(400, exc.message, exc.code) from exc

        persona = (
            self.db.query(Persona)
            .filter(Persona.id == data.persona_id, Persona.user_id == self.user_id)
            .first()
        )
        if not persona:
            raise ChatServiceError(404, "人格角色不存在", "PERSONA_NOT_FOUND")
        perf_logger.info(
            "chat_perf stage=persona_loaded user_id=%s persona_id=%s elapsed_ms=%s",
            self.user_id,
            data.persona_id,
            int((perf_counter() - started) * 1000),
        )

        session_created = False
        if data.session_id and data.session_id > 0:
            session = (
                self.db.query(ChatSession)
                .filter(ChatSession.id == data.session_id, ChatSession.user_id == self.user_id)
                .first()
            )
            if not session:
                raise ChatServiceError(404, "会话不存在", "SESSION_NOT_FOUND")
            if session.persona_id != data.persona_id:
                raise ChatServiceError(400, "会话与角色不匹配", "BAD_PERSONA")
        else:
            session = ChatSession(
                user_id=self.user_id,
                persona_id=data.persona_id,
                title=self._session_title(content, data.message_type),
            )
            self.db.add(session)
            self.db.flush()
            session_created = True
        perf_logger.info(
            "chat_perf stage=session_ready user_id=%s session_id=%s session_created=%s elapsed_ms=%s",
            self.user_id,
            session.id,
            session_created,
            int((perf_counter() - started) * 1000),
        )

        user_message = Message(
            session_id=session.id,
            user_id=self.user_id,
            role="user",
            content=content,
            message_type=data.message_type,
            media_url=data.media_url,
            client_message_id=client_message_id,
            request_id=request_id,
            request_fingerprint=request_fingerprint,
            provider=provider,
            model=model,
            api_config_encrypted=api_config_encrypted,
            persona_mode=data.persona_mode,
            roleplay_mode=data.roleplay_mode,
            status="queued",
        )
        self.db.add(user_message)
        try:
            self.db.commit()
            self.db.refresh(user_message)
        except IntegrityError as exc:
            self.db.rollback()
            existing = get_job_by_client_message_id(self.db, self.user_id, client_message_id)
            if existing is not None:
                return self._duplicate_prepared(existing, data, content, request_fingerprint)
            raise ChatServiceError(409, "消息请求重复", "CLIENT_MESSAGE_ID_CONFLICT") from exc
        perf_logger.info(
            "chat_perf stage=user_message_saved user_id=%s session_id=%s user_message_id=%s elapsed_ms=%s",
            self.user_id,
            session.id,
            user_message.id,
            int((perf_counter() - started) * 1000),
        )

        return PreparedChat(
            session=session,
            session_created=session_created,
            persona=persona,
            user_message=user_message,
            llm_messages=[],
            provider=provider,
            client=client,
            model=model,
            persona_mode=data.persona_mode,
            roleplay_mode=data.roleplay_mode,
            delay_seconds=parse_delay_seconds(content),
            affinity_score=None,
            request_id=request_id,
        )

    def build_queue_payload(self, data: ChatInput) -> tuple[dict[str, Any], QueuedChatResult]:
        started = perf_counter()
        prepared = self.prepare_user_message(data)
        perf_logger.info(
            "chat_perf stage=queue_payload_built user_id=%s session_id=%s user_message_id=%s elapsed_ms=%s",
            self.user_id,
            prepared.session.id,
            prepared.user_message.id,
            int((perf_counter() - started) * 1000),
        )
        return build_chat_queue_payload(self.user_id, data, prepared)

    @staticmethod
    def _normalize_client_message_id(value: str | None) -> str:
        if not value:
            return str(uuid4())
        try:
            return str(UUID(str(value)))
        except (TypeError, ValueError, AttributeError) as exc:
            raise ChatServiceError(400, "client_message_id 必须是 UUID", "BAD_CLIENT_MESSAGE_ID") from exc

    def _duplicate_prepared(
        self,
        job: Message,
        data: ChatInput,
        content: str,
        request_fingerprint: str,
    ) -> PreparedChat:
        session = (
            self.db.query(ChatSession)
            .filter(ChatSession.id == job.session_id, ChatSession.user_id == self.user_id)
            .first()
        )
        if session is None:
            raise ChatServiceError(409, "重复请求关联的会话不存在", "CLIENT_MESSAGE_ID_CONFLICT")
        explicit_provider_conflict = bool(
            data.provider
            and (data.provider.strip().lower() != (job.provider or "").strip().lower())
        )
        explicit_model_conflict = bool(
            data.model and data.model.strip() != (job.model or "").strip()
        )
        fingerprint_conflict = bool(
            job.request_fingerprint
            and not fingerprints_match(job.request_fingerprint, request_fingerprint)
        )
        legacy_config_conflict = bool(
            not job.request_fingerprint
            and not self._legacy_duplicate_config_matches(job, data)
        )
        if (
            session.persona_id != data.persona_id
            or (data.session_id and data.session_id != session.id)
            or not self._same_request_content(job, content)
            or job.message_type != data.message_type
            or (job.media_url or None) != (data.media_url or None)
            or explicit_provider_conflict
            or explicit_model_conflict
            or fingerprint_conflict
            or legacy_config_conflict
        ):
            raise ChatServiceError(409, "client_message_id 已用于其他消息", "CLIENT_MESSAGE_ID_CONFLICT")
        persona = (
            self.db.query(Persona)
            .filter(Persona.id == session.persona_id, Persona.user_id == self.user_id)
            .first()
        )
        if persona is None:
            raise ChatServiceError(404, "人格角色不存在", "PERSONA_NOT_FOUND")
        return PreparedChat(
            session=session,
            session_created=False,
            persona=persona,
            user_message=job,
            llm_messages=[],
            provider=job.provider or data.provider or "",
            client=None,
            model=job.model or data.model or "",
            persona_mode=bool(getattr(job, "persona_mode", data.persona_mode)),
            roleplay_mode=bool(getattr(job, "roleplay_mode", data.roleplay_mode)),
            delay_seconds=parse_delay_seconds(content),
            affinity_score=None,
            request_id=job.request_id,
            should_enqueue=job.status == "queued" and not job.queue_id,
            duplicate=True,
        )

    @staticmethod
    def _legacy_duplicate_config_matches(job: Message, data: ChatInput) -> bool:
        effective_provider = (data.provider or job.provider or "").strip().lower()
        if effective_provider != "custom":
            return True
        if not job.api_config_encrypted:
            # Jobs created before fingerprints cannot be reconstructed after
            # their terminal credential envelope has been cleared.
            return True
        if not data.api_key or not data.api_endpoint:
            return False
        try:
            stored = decrypt_api_config(job.api_config_encrypted) or {}
        except CredentialEnvelopeError:
            return False
        stored_values = normalized_config_values(
            stored.get("provider"),
            stored.get("model"),
            stored.get("endpoint"),
            stored.get("api_key"),
        )
        incoming_values = normalized_config_values(
            effective_provider,
            data.model or job.model,
            data.api_endpoint,
            data.api_key,
        )
        return all(
            hmac.compare_digest(stored_value, incoming_value)
            for stored_value, incoming_value in zip(stored_values, incoming_values)
        )

    @staticmethod
    def _same_request_content(job: Message, content: str) -> bool:
        if job.message_type != "transfer":
            return job.content == content
        try:
            stored = json.loads(job.content)
            incoming = json.loads(content)
        except (TypeError, json.JSONDecodeError):
            return job.content == content
        if not isinstance(stored, dict) or not isinstance(incoming, dict):
            return job.content == content
        keys = ("transfer_id", "amount", "note")
        return all(str(stored.get(key) or "") == str(incoming.get(key) or "") for key in keys)

    def complete_queued_message(self, payload: dict[str, Any]) -> ChatResult:
        started_total = perf_counter()
        self.processing_token = None
        perf_logger.info(
            "chat_perf stage=worker_message_started user_id=%s session_id=%s user_message_id=%s client_message_id=%s queue_wait_ms=%s",
            self.user_id,
            payload.get("session_id"),
            payload.get("user_message_id"),
            payload.get("client_message_id"),
            _queue_wait_ms(payload),
        )
        session = (
            self.db.query(ChatSession)
            .filter(ChatSession.id == int(payload["session_id"]), ChatSession.user_id == self.user_id)
            .first()
        )
        if not session:
            raise ChatServiceError(404, "会话不存在", "SESSION_NOT_FOUND")
        persona = (
            self.db.query(Persona)
            .filter(Persona.id == int(payload["persona_id"]), Persona.user_id == self.user_id)
            .first()
        )
        if not persona:
            raise ChatServiceError(404, "人格角色不存在", "PERSONA_NOT_FOUND")
        user_message = (
            self.db.query(Message)
            .filter(
                Message.id == int(payload["user_message_id"]),
                Message.session_id == session.id,
                Message.user_id == self.user_id,
                Message.role == "user",
            )
            .first()
        )
        if not user_message:
            raise ChatServiceError(404, "用户消息不存在", "MESSAGE_NOT_FOUND")
        if user_message.status in {"sent", "failed"}:
            return self._terminal_result(user_message, persona)

        self._claim_job(user_message.id, payload)
        user_message = self.db.query(Message).filter(Message.id == user_message.id).first()
        if user_message is None:
            raise ChatServiceError(404, "用户消息不存在", "MESSAGE_NOT_FOUND")

        credentials: dict[str, Any] = {}
        try:
            credentials = decrypt_api_config(
                user_message.api_config_encrypted or payload.get("api_config_encrypted")
            ) or {}
        except CredentialEnvelopeError as exc:
            raise ChatServiceError(400, str(exc), "LLM_AUTH_FAILED") from exc
        # Drain jobs created by the previous release; new jobs never place these
        # plaintext fields in Redis.
        if not credentials and payload.get("provider") == "custom":
            credentials = {
                "api_key": payload.get("api_key"),
                "endpoint": payload.get("api_endpoint"),
                "model": payload.get("model"),
            }
        provider, client, model = self.llm_gateway.resolve_provider(
            user_message.provider or payload.get("provider"),
            credentials.get("api_key"),
            credentials.get("endpoint"),
            user_message.model or credentials.get("model") or payload.get("model"),
        )
        prepared = self._build_worker_prepared(
            payload=payload,
            session=session,
            persona=persona,
            user_message=user_message,
            provider=provider,
            client=client,
            model=model,
        )
        perf_logger.info(
            "chat_perf stage=worker_context_loaded user_id=%s session_id=%s user_message_id=%s elapsed_ms=%s",
            self.user_id,
            session.id,
            user_message.id,
            int((perf_counter() - started_total) * 1000),
        )

        reply_parts: list[str] = []
        if not prepared.persona_mode:
            reply_parts.append("【提示：当前对话由 AI 模拟生成，非真实人类参与】\n\n")

        started = perf_counter()
        status = "ok"
        usage: dict[str, int | None] = {"prompt_tokens": None, "completion_tokens": None, "latency_ms": None}
        try:
            with acquire_llm_slot(self.user_id):
                perf_logger.info(
                    "chat_perf stage=llm_request_started user_id=%s session_id=%s user_message_id=%s provider=%s model=%s streaming=false ttft_ms=null",
                    self.user_id,
                    session.id,
                    user_message.id,
                    prepared.provider,
                    prepared.model,
                )
                reply, usage = self.llm_gateway.chat(
                    prepared.llm_messages,
                    provider=prepared.provider,
                    client=prepared.client,
                    model=prepared.model,
                )
            if not reply.strip():
                raise LLMGatewayError("LLM_EMPTY_RESPONSE", "模型未返回有效内容", prepared.provider)
            reply_parts.append(clean_chat_mode_reply(reply, prepared))
            perf_logger.info(
                "chat_perf stage=llm_request_completed user_id=%s session_id=%s user_message_id=%s provider=%s model=%s llm_latency_ms=%s elapsed_ms=%s prompt_tokens=%s completion_tokens=%s reply_chars=%s",
                self.user_id,
                session.id,
                user_message.id,
                prepared.provider,
                prepared.model,
                usage.get("latency_ms"),
                int((perf_counter() - started) * 1000),
                usage.get("prompt_tokens"),
                usage.get("completion_tokens"),
                len(reply),
            )
        except LLMConcurrencyError as exc:
            status = "error"
            log_llm_request(self.db, self.user_id, prepared, status, int((perf_counter() - started) * 1000))
            raise ChatServiceError(503, exc.message, exc.code) from exc
        except LLMGatewayError as exc:
            status = "error"
            log_llm_request(self.db, self.user_id, prepared, status, int((perf_counter() - started) * 1000))
            raise ChatServiceError(502, exc.message, exc.code) from exc
        except Exception as exc:
            status = "error"
            log_llm_request(self.db, self.user_id, prepared, status, int((perf_counter() - started) * 1000))
            raise ChatServiceError(502, f"LLM 调用失败: {exc}", "LLM_FAILED") from exc

        latency_ms = usage.get("latency_ms") or int((perf_counter() - started) * 1000)
        log_llm_request(
            self.db,
            self.user_id,
            prepared,
            status,
            latency_ms,
            usage.get("prompt_tokens"),
            usage.get("completion_tokens"),
        )
        save_started = perf_counter()
        reply, transfer_update = self.apply_transfer_acceptance(prepared.user_message, "".join(reply_parts))
        message_id, reply, message_type, media_url = self.save_assistant_reply(prepared, reply)
        if message_id is None:
            self.db.rollback()
            raise ChatServiceError(502, "模型未返回有效内容", "LLM_EMPTY_RESPONSE")
        self._complete_success(user_message.id, message_id)
        perf_logger.info(
            "chat_perf stage=assistant_reply_saved user_id=%s session_id=%s user_message_id=%s assistant_message_id=%s message_type=%s stage_ms=%s elapsed_ms=%s",
            self.user_id,
            session.id,
            user_message.id,
            message_id,
            message_type,
            int((perf_counter() - save_started) * 1000),
            int((perf_counter() - started_total) * 1000),
        )
        perf_logger.info(
            "chat_perf stage=worker_message_completed user_id=%s session_id=%s user_message_id=%s assistant_message_id=%s total_ms=%s",
            self.user_id,
            session.id,
            user_message.id,
            message_id,
            int((perf_counter() - started_total) * 1000),
        )
        return ChatResult(
            session_id=session.id,
            reply=reply,
            persona_name=persona.name,
            message_id=message_id,
            message_type=message_type,
            media_url=media_url,
            affinity_score=prepared.affinity_score,
            transfer_update_message_id=transfer_update[0] if transfer_update else None,
            transfer_update_content=transfer_update[1] if transfer_update else None,
            request_id=user_message.request_id or payload.get("request_id"),
            client_message_id=user_message.client_message_id,
            user_message_id=user_message.id,
        )

    def _claim_job(self, message_id: int, payload: dict[str, Any]) -> None:
        now = utcnow()
        token = uuid4().hex
        self.processing_token = token
        reclaimed = bool(payload.get("_queue_reclaimed") or payload.get("_reclaimed"))
        claimable = Message.status == "queued"
        if reclaimed:
            reclaim_age_seconds = max(1, LLM_QUEUE_VISIBILITY_TIMEOUT_SECONDS - 5)
            cutoff = now - timedelta(seconds=reclaim_age_seconds)
            claimable = or_(
                Message.status == "queued",
                and_(
                    Message.status == "generating",
                    Message.processing_started_at.is_not(None),
                    Message.processing_started_at <= cutoff,
                ),
            )
        updated = (
            self.db.query(Message)
            .filter(
                Message.id == message_id,
                Message.user_id == self.user_id,
                Message.role == "user",
                claimable,
            )
            .update(
                {
                    Message.status: "generating",
                    Message.processing_started_at: now,
                    Message.processing_token: token,
                    Message.error_code: None,
                    Message.error_message: None,
                    Message.updated_at: now,
                },
                synchronize_session=False,
            )
        )
        self.db.commit()
        if updated != 1:
            raise ChatServiceError(409, "任务已由其他 worker 处理", "CHAT_JOB_CLAIM_LOST")

    def _build_worker_prepared(
        self,
        *,
        payload: dict[str, Any],
        session: ChatSession,
        persona: Persona,
        user_message: Message,
        provider: str,
        client: Any,
        model: str,
    ) -> PreparedChat:
        started = perf_counter()
        history = (
            self.db.query(Message)
            .filter(
                Message.session_id == session.id,
                Message.id != user_message.id,
                or_(Message.role == "ai", Message.status == "sent"),
            )
            .order_by(Message.created_at, Message.id)
            .all()
        )
        first_attempt = int(user_message.attempt_count or 0) <= 1
        if first_attempt:
            for event in extract_memory_events(
                self.db,
                self.user_id,
                persona.id,
                user_message.content,
            ):
                if event.confirmed:
                    self.memory_service.index_event(event)
            delay_seconds = parse_delay_seconds(user_message.content)
            if delay_seconds:
                schedule_delayed_message(
                    self.user_id,
                    persona.id,
                    build_reminder_message(user_message.content),
                    delay_seconds,
                )
        affinity_score = adjust_affinity(
            self.db,
            self.user_id,
            persona,
            user_message.content if first_attempt else "",
        )
        memory_block = memory_context(self.db, self.user_id, persona.id)
        semantic_memory = self.memory_service.recall_text(
            self.user_id,
            persona.id,
            user_message.content,
        )
        if semantic_memory:
            memory_block += "\n【语义记忆】\n" + semantic_memory
        summary_block = self.summary_service.latest_summary_text(session.id)
        image_summary, audio_summary, video_summary = self._analyze_media(user_message)
        capabilities = {"sticker", "transfer"}
        if self.tts_gateway.available:
            capabilities.add("voice")
        if self.image_gateway.available:
            capabilities.add("image")
        requested_action = detect_requested_action(user_message.content)
        if requested_action == "voice" and "voice" not in capabilities:
            raise ChatServiceError(503, "当前未配置语音合成服务", "AI_VOICE_UNAVAILABLE")
        if requested_action == "image" and "image" not in capabilities:
            raise ChatServiceError(503, "当前未配置图像生成服务", "IMAGE_GENERATION_UNAVAILABLE")
        llm_messages = build_chat_messages(
            persona=persona,
            history=history,
            user_msg=user_message.content,
            memory_block=memory_block,
            affinity_block=affinity_instruction(affinity_score, persona),
            summary_block=summary_block,
            media_url=user_message.media_url,
            message_type=user_message.message_type,
            image_summary=image_summary,
            audio_summary=audio_summary,
            video_summary=video_summary,
            roleplay=bool(getattr(user_message, "roleplay_mode", payload.get("roleplay_mode", False))),
            assistant_capabilities=capabilities,
            requested_action=requested_action,
        )
        perf_logger.info(
            "chat_perf stage=prompt_built user_id=%s session_id=%s user_message_id=%s provider=%s model=%s message_count=%s elapsed_ms=%s streaming=false ttft_ms=null",
            self.user_id,
            session.id,
            user_message.id,
            provider,
            model,
            len(llm_messages),
            int((perf_counter() - started) * 1000),
        )
        return PreparedChat(
            session=session,
            session_created=bool(payload.get("session_created")),
            persona=persona,
            user_message=user_message,
            llm_messages=llm_messages,
            provider=provider,
            client=client,
            model=model,
            persona_mode=bool(getattr(user_message, "persona_mode", payload.get("persona_mode", True))),
            roleplay_mode=bool(getattr(user_message, "roleplay_mode", payload.get("roleplay_mode", False))),
            delay_seconds=parse_delay_seconds(user_message.content),
            affinity_score=affinity_score,
            request_id=user_message.request_id,
        )

    def _analyze_media(self, user_message: Message) -> tuple[str | None, str | None, str | None]:
        if not self.capability_router.supports(user_message.message_type) or not user_message.media_url:
            return self.context_builder.media_context(user_message.message_type, None).as_prompt_parts()
        if user_message.media_analysis_status == "completed" and user_message.media_analysis_text:
            return self.context_builder.media_context(
                user_message.message_type,
                user_message.media_analysis_text,
            ).as_prompt_parts()
        try:
            asset = resolve_chat_media(
                self.user_id,
                user_message.message_type,
                user_message.media_url,
            )
        except ChatMediaError as exc:
            logger.error(
                "media_analysis_failed user_id=%s session_id=%s message_id=%s modality=%s error_code=%s",
                self.user_id,
                user_message.session_id,
                user_message.id,
                user_message.message_type,
                exc.code,
            )
            raise ChatServiceError(400, exc.message, exc.code) from exc

        selection = self.capability_router.selection_for(user_message.message_type)
        user_message.media_analysis_status = "processing"
        user_message.media_analysis_provider = selection.provider
        user_message.media_analysis_model = selection.model
        self.db.commit()
        logger.info(
            "media_analysis_started user_id=%s session_id=%s message_id=%s modality=%s provider=%s model=%s",
            self.user_id,
            user_message.session_id,
            user_message.id,
            user_message.message_type,
            selection.provider,
            selection.model,
        )
        try:
            with acquire_llm_slot(self.user_id):
                analysis = self.capability_router.analyze_media(
                    user_message.message_type,
                    asset,
                    user_message.content,
                )
        except LLMConcurrencyError as exc:
            logger.error(
                "media_analysis_failed user_id=%s session_id=%s message_id=%s modality=%s error_code=%s",
                self.user_id,
                user_message.session_id,
                user_message.id,
                user_message.message_type,
                exc.code,
            )
            raise ChatServiceError(503, exc.message, exc.code) from exc
        except LLMGatewayError as exc:
            user_message.media_analysis_status = "failed"
            self.db.commit()
            logger.error(
                "media_analysis_failed user_id=%s session_id=%s message_id=%s modality=%s error_code=%s",
                self.user_id,
                user_message.session_id,
                user_message.id,
                user_message.message_type,
                exc.code,
            )
            raise ChatServiceError(502, exc.message, exc.code) from exc
        if not analysis.strip():
            code = selection.empty_error_code
            user_message.media_analysis_status = "failed"
            self.db.commit()
            logger.error(
                "media_analysis_failed user_id=%s session_id=%s message_id=%s modality=%s error_code=%s",
                self.user_id,
                user_message.session_id,
                user_message.id,
                user_message.message_type,
                code,
            )
            raise ChatServiceError(502, "媒体识别结果为空", code)
        user_message.media_analysis_text = analysis.strip()[:4000]
        user_message.media_analysis_status = "completed"
        self.db.commit()
        logger.info(
            "media_analysis_completed user_id=%s session_id=%s message_id=%s modality=%s provider=%s model=%s result_chars=%s",
            self.user_id,
            user_message.session_id,
            user_message.id,
            user_message.message_type,
            selection.provider,
            selection.model,
            len(user_message.media_analysis_text),
        )
        return self.context_builder.media_context(
            user_message.message_type,
            user_message.media_analysis_text,
        ).as_prompt_parts()

    def _complete_success(self, user_message_id: int, result_message_id: int) -> None:
        self.db.flush()
        job = (
            self.db.query(Message)
            .filter(
                Message.id == user_message_id,
                Message.user_id == self.user_id,
                Message.role == "user",
                Message.status == "generating",
                Message.processing_token == self.processing_token,
            )
            .with_for_update()
            .first()
        )
        if job is None:
            self.db.rollback()
            raise ChatServiceError(409, "任务处理权已失效", "CHAT_JOB_CLAIM_LOST")
        job.status = "sent"
        job.result_message_id = result_message_id
        job.error_code = None
        job.error_message = None
        job.api_config_encrypted = None
        job.processing_token = None
        job.finished_at = utcnow()
        self.db.commit()
        self._refresh_summary_safely(job.session_id)

    def _terminal_result(self, job: Message, persona: Persona) -> ChatResult:
        if job.status == "failed":
            raise ChatServiceError(
                409,
                job.error_message or "消息处理失败",
                job.error_code or "CHAT_INTERNAL_ERROR",
            )
        reply = (
            self.db.query(Message)
            .filter(Message.id == job.result_message_id, Message.role == "ai")
            .first()
            if job.result_message_id
            else None
        )
        if reply is None:
            raise ChatServiceError(500, "聊天结果不存在", "CHAT_RESULT_MISSING")
        return ChatResult(
            session_id=job.session_id,
            reply=reply.content,
            persona_name=persona.name,
            message_id=reply.id,
            message_type=reply.message_type,
            media_url=reply.media_url,
            affinity_score=None,
            request_id=job.request_id,
            client_message_id=job.client_message_id,
            user_message_id=job.id,
        )

    def _refresh_summary_safely(self, session_id: int) -> None:
        try:
            if self.summary_service.message_window_needs_summary(session_id):
                self.summary_service.refresh_summary(session_id)
        except Exception:
            self.db.rollback()
            logger.exception("conversation_summary_refresh_failed session_id=%s", session_id)

    def mark_message_failed(
        self,
        message_id: int,
        code: str = "CHAT_INTERNAL_ERROR",
        message: str = "消息处理失败，请稍后重试",
        request_id: str | None = None,
    ) -> bool:
        return fail_job(
            self.db,
            message_id,
            code=code,
            message=message,
            request_id=request_id,
            expected_processing_token=self.processing_token,
        )

    def accept_transfer(self, message_id: int) -> tuple[int, int, str]:
        message = (
            self.db.query(Message)
            .join(ChatSession, Message.session_id == ChatSession.id)
            .filter(
                Message.id == message_id,
                ChatSession.user_id == self.user_id,
                Message.role == "ai",
                Message.message_type == "transfer",
            )
            .first()
        )
        if not message:
            raise ChatServiceError(404, "转账消息不存在", "TRANSFER_NOT_FOUND")
        try:
            payload = json.loads(message.content)
        except Exception as exc:
            raise ChatServiceError(400, "转账消息格式无效", "BAD_TRANSFER_PAYLOAD") from exc
        if payload.get("status") == "accepted":
            return message.id, message.session_id, message.content
        if payload.get("status", "pending") != "pending":
            raise ChatServiceError(400, "当前转账状态不可收款", "TRANSFER_NOT_PENDING")

        payload["status"] = "accepted"
        message.content = json.dumps(payload, ensure_ascii=False)
        self.db.commit()
        self.db.refresh(message)
        return message.id, message.session_id, message.content

    def apply_transfer_acceptance(self, user_message: Message, reply: str) -> tuple[str, tuple[int, str] | None]:
        """Persist an explicit model transfer action before exposing its text reply."""
        if not _AI_TRANSFER_ACCEPT_PATTERN.search(reply):
            return reply, None

        clean_reply = _AI_TRANSFER_ACCEPT_PATTERN.sub("", reply).strip()
        if user_message.role != "user" or user_message.message_type != "transfer":
            return clean_reply, None
        try:
            payload = json.loads(user_message.content)
        except Exception:
            return clean_reply, None
        if not isinstance(payload, dict) or payload.get("status", "pending") != "pending":
            return clean_reply, None

        payload["status"] = "accepted"
        user_message.content = json.dumps(payload, ensure_ascii=False)
        return clean_reply, (user_message.id, user_message.content)

    def assist_input(
        self,
        text: str,
        action: str,
        persona_id: int | None = None,
        provider: str | None = None,
        api_key: str | None = None,
        api_endpoint: str | None = None,
        model: str | None = None,
    ) -> str:
        source = text.strip()
        assist_action = action.strip()
        if not source:
            raise ChatServiceError(400, "请先输入需要处理的内容", "EMPTY_ASSIST_TEXT")
        if not assist_action:
            raise ChatServiceError(400, "缺少输入增强动作", "EMPTY_ASSIST_ACTION")

        persona_hint = ""
        if persona_id:
            persona = (
                self.db.query(Persona)
                .filter(Persona.id == persona_id, Persona.user_id == self.user_id)
                .first()
            )
            if persona:
                persona_hint = f"\n当前聊天对象：{persona.name}。改写应适合发给这个对象。"

        system_prompt = (
            "你是聊天输入改写助手。只输出用户可直接发送的一段中文文本，"
            "不要解释，不要加标题，不要包含引号。"
        )
        user_prompt = (
            f"任务：{assist_action}\n"
            f"{persona_hint}\n"
            "要求：保留原意，语气自然，长度接近原文；如果任务是续写，可适度延展。\n"
            f"原文：\n{source}"
        )
        resolved_provider, client, resolved_model = self.llm_gateway.resolve_provider(
            provider,
            api_key,
            api_endpoint,
            model,
        )
        try:
            with acquire_llm_slot(self.user_id):
                reply, _ = self.llm_gateway.chat(
                    [
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_prompt},
                    ],
                    provider=resolved_provider,
                    client=client,
                    model=resolved_model,
                )
        except LLMConcurrencyError as exc:
            raise ChatServiceError(503, exc.message, exc.code) from exc
        except LLMGatewayError as exc:
            raise ChatServiceError(502, exc.message, exc.code) from exc
        return reply.strip().strip('"').strip("'")

    def _session_title(self, content: str, message_type: str) -> str:
        if message_type == "transfer":
            try:
                payload = json.loads(content)
                amount = str(payload.get("amount") or "0.00")
                return f"模拟转账 ¥{amount}"
            except Exception:
                return "模拟转账"
        if message_type == "image":
            return content[:20] if content and content != "__IMAGE_ATTACHMENT__" else "图片"
        if message_type == "voice":
            return "语音"
        if message_type == "video":
            return content[:20] if content and content != "__VIDEO_ATTACHMENT__" else "视频"
        return content[:20]

    def save_assistant_reply(self, prepared: PreparedChat, reply: str) -> tuple[int | None, str, str, str | None]:
        if not reply.strip():
            return None, reply, "text", None
        reply = clean_chat_mode_reply(reply, prepared)
        filtered = filter_content(reply, self.user_id, prepared.persona.id)["content"]
        try:
            action = parse_assistant_action(filtered)
        except AssistantActionError as exc:
            raise ChatServiceError(502, exc.message, exc.code) from exc
        requested_action = detect_requested_action(prepared.user_message.content)
        if action.kind is AssistantActionKind.TEXT and requested_action == "voice":
            action = AssistantAction(kind=AssistantActionKind.VOICE, text=action.text)
        elif action.kind is AssistantActionKind.TEXT and requested_action in {"sticker", "meme"}:
            action = AssistantAction(
                kind=AssistantActionKind.STICKER,
                sticker_keyword=(action.text or "开心")[:40],
            )
        elif action.kind is AssistantActionKind.TEXT and requested_action == "image":
            action = AssistantAction(
                kind=AssistantActionKind.IMAGE,
                image_prompt=prepared.user_message.content[:1000],
            )

        content = action.text
        message_type = "text"
        media_url: str | None = None
        if action.kind is AssistantActionKind.TRANSFER:
            transfer_payload = self._build_transfer_payload(action.amount or "", action.note)
            if transfer_payload is None:
                raise ChatServiceError(502, "模型返回的转账动作无效", "ASSISTANT_ACTION_INVALID")
            content = json.dumps(transfer_payload, ensure_ascii=False)
            message_type = "transfer"
        elif action.kind is AssistantActionKind.VOICE:
            voice_id = self._resolve_ai_voice_id(prepared.persona, action.voice_id)
            try:
                media_url = self.tts_gateway.synthesize(text=action.text, voice_id=voice_id)
                content = self.tts_gateway.last_spoken_text or action.text
            except TTSGatewayError as exc:
                status_code = 503 if exc.code == "AI_VOICE_UNAVAILABLE" else 502
                raise ChatServiceError(status_code, exc.message, exc.code) from exc
            if not media_url:
                raise ChatServiceError(502, "语音生成失败", "TTS_FAILED")
            message_type = "voice"
        elif action.kind is AssistantActionKind.IMAGE:
            try:
                media_url = self.image_gateway.generate(action.image_prompt or "", self.user_id)
            except ImageGatewayError as exc:
                status_code = 429 if exc.code == "IMAGE_RATE_LIMITED" else (
                    503 if exc.code == "IMAGE_GENERATION_UNAVAILABLE" else 502
                )
                raise ChatServiceError(status_code, exc.message, exc.code) from exc
            content = ""
            message_type = "image"
        elif action.kind is AssistantActionKind.STICKER:
            sticker = resolve_sticker_reply(
                f"[表情包：{action.sticker_keyword or '开心'}]",
                prepared.persona,
            )
            if not sticker.media_url:
                raise ChatServiceError(502, "没有找到可用表情包", "STICKER_NOT_FOUND")
            sticker_path = Path(__file__).resolve().parents[2] / sticker.media_url.lstrip("/")
            if not sticker_path.is_file():
                raise ChatServiceError(502, "表情包文件不存在", "STICKER_NOT_FOUND")
            content = sticker.content
            message_type = "meme"
            media_url = sticker.media_url
        elif not content.strip():
            return None, content, "text", None

        message = Message(
            session_id=prepared.session.id,
            user_id=self.user_id,
            role="ai",
            content=content,
            message_type=message_type,
            media_url=media_url,
            status="sent",
        )
        self.db.add(message)
        self.db.flush()
        return message.id, content, message_type, media_url

    def _extract_ai_transfer_payload(self, reply: str) -> dict[str, str] | None:
        match = _AI_TRANSFER_PATTERN.search(reply)
        if match:
            return self._build_transfer_payload(match.group("amount"), match.group("note") or "")

        json_payload = self._extract_ai_transfer_json(reply)
        if json_payload:
            return json_payload

        match = _AI_TRANSFER_TEXT_PATTERN.search(reply)
        if match:
            return self._build_transfer_payload(match.group("amount"), match.group("note") or "")
        return None

    def _extract_ai_voice_payload(self, reply: str) -> dict[str, str] | None:
        match = _AI_VOICE_PATTERN.search(reply)
        if match:
            attrs = self._parse_voice_marker_attrs(match.group("body") or "")
            text = attrs.get("text", "").strip()
            if not text:
                return None
            payload = {"text": text[:240]}
            if attrs.get("voice"):
                payload["voice_id"] = attrs["voice"][:40]
            return payload

        candidate = reply.strip()
        if "{" in candidate and "}" in candidate:
            candidate = candidate[candidate.find("{") : candidate.rfind("}") + 1]
        try:
            payload = json.loads(candidate)
        except Exception:
            return None
        if not isinstance(payload, dict):
            return None
        payload_type = str(payload.get("type") or payload.get("message_type") or "").lower()
        if payload_type not in {"voice", "ai_voice"}:
            return None
        text = str(payload.get("text") or payload.get("content") or "").strip()
        if not text:
            return None
        result = {"text": text[:240]}
        voice_id = str(payload.get("voice") or payload.get("voice_id") or "").strip()
        if voice_id:
            result["voice_id"] = voice_id[:40]
        return result

    @staticmethod
    def _parse_voice_marker_attrs(body: str) -> dict[str, str]:
        attrs: dict[str, str] = {}
        voice_match = re.search(r"(?:^|\s)voice=(?P<voice>[A-Za-z0-9_.-]{1,40})\s*$", body)
        text_part = body
        if voice_match:
            attrs["voice"] = voice_match.group("voice")
            text_part = body[: voice_match.start()].strip()
        if text_part.startswith("text="):
            attrs["text"] = text_part[5:].strip()
        return attrs

    def _resolve_ai_voice_id(self, persona: Persona, requested_voice_id: str | None = None) -> str:
        if requested_voice_id:
            return resolve_voice_id(requested_voice_id).id
        persona_data = persona.persona_data or {}
        voice_config = persona_data.get("voice") if isinstance(persona_data, dict) else None
        if isinstance(voice_config, dict):
            return resolve_voice_id(str(voice_config.get("voice_id") or "")).id
        return resolve_voice_id(None).id

    def _synthesize_ai_voice(self, text: str, voice_id: str) -> str:
        return self.tts_gateway.synthesize(text=text, voice_id=voice_id)

    def _extract_ai_transfer_json(self, reply: str) -> dict[str, str] | None:
        text = reply.strip()
        candidates = [text]
        if "{" in text and "}" in text:
            candidates.append(text[text.find("{") : text.rfind("}") + 1])
        for candidate in candidates:
            try:
                payload = json.loads(candidate)
            except Exception:
                continue
            if not isinstance(payload, dict):
                continue
            nested = payload.get("transfer")
            if isinstance(nested, dict):
                payload = nested
            payload_type = str(payload.get("type") or payload.get("message_type") or "").lower()
            if payload_type and payload_type not in {"transfer", "ai_transfer"}:
                continue
            amount = payload.get("amount")
            if amount is None:
                continue
            return self._build_transfer_payload(str(amount), str(payload.get("note") or ""))
        return None

    def _build_transfer_payload(self, amount: str, note: str) -> dict[str, str] | None:
        try:
            numeric_amount = float(amount)
        except ValueError:
            return None
        if numeric_amount <= 0:
            return None
        note = (note or "").strip()[:80]
        return {
            "transfer_id": f"ai-{prepared_safe_uuid()}",
            "amount": f"{numeric_amount:.2f}",
            "note": note,
            "status": "pending",
        }


def prepared_safe_uuid() -> str:
    import uuid

    return uuid.uuid4().hex


def _queue_wait_ms(payload: dict[str, Any]) -> int | None:
    try:
        enqueued_at_ms = int(payload.get("enqueued_at_ms") or 0)
    except (TypeError, ValueError):
        return None
    if enqueued_at_ms <= 0:
        return None
    import time

    return int(time.time() * 1000) - enqueued_at_ms
