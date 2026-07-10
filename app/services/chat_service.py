"""Chat orchestration shared by HTTP and WebSocket routes."""

from __future__ import annotations

import json
import logging
import re
from time import perf_counter
from typing import Any

from sqlalchemy.orm import Session

from app.models.models import ChatSession, Message, Persona
from app.chat.llm_log import log_llm_request
from app.chat.queue_payload import build_chat_queue_payload
from app.chat.reply_cleaner import clean_chat_mode_reply
from app.chat.types import (
    ChatInput,
    ChatResult,
    ChatServiceError,
    PreparedChat,
    QueuedChatResult,
)
from app.managers.concurrency import LLMConcurrencyError, acquire_llm_slot
from app.services.conversation_summary import ConversationSummaryService
from app.domain.content_filter import filter_content
from app.llm.gateway import LLMGateway, LLMGatewayError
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
from app.domain.prompt_engine import build_chat_messages
from app.domain.sticker_service import resolve_sticker_reply
from app.tts.gateway import TTSGateway, TTSGatewayError
from app.tts.providers import resolve_voice_id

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
        self.tts_gateway = TTSGateway()
        self.memory_service = MemoryService(db)
        self.summary_service = ConversationSummaryService(db)

    def prepare_user_message(self, data: ChatInput) -> PreparedChat:
        started = perf_counter()
        content = data.message.strip()
        is_image_message = data.message_type == "image" and bool(data.media_url)
        is_voice_message = data.message_type == "voice" and bool(data.media_url)
        if not content and not is_image_message and not is_voice_message:
            raise ChatServiceError(400, "消息内容不能为空", "EMPTY_MESSAGE")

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
            self.db.commit()
            self.db.refresh(session)
            session_created = True
        perf_logger.info(
            "chat_perf stage=session_ready user_id=%s session_id=%s session_created=%s elapsed_ms=%s",
            self.user_id,
            session.id,
            session_created,
            int((perf_counter() - started) * 1000),
        )

        history = (
            self.db.query(Message)
            .filter(Message.session_id == session.id)
            .order_by(Message.created_at, Message.id)
            .all()
        )
        perf_logger.info(
            "chat_perf stage=history_loaded user_id=%s session_id=%s history_count=%s elapsed_ms=%s",
            self.user_id,
            session.id,
            len(history),
            int((perf_counter() - started) * 1000),
        )

        user_message = Message(
            session_id=session.id,
            role="user",
            content=content,
            message_type=data.message_type,
            media_url=data.media_url,
            client_message_id=data.client_message_id,
            status="sent",
        )
        self.db.add(user_message)
        self.db.commit()
        self.db.refresh(user_message)
        perf_logger.info(
            "chat_perf stage=user_message_saved user_id=%s session_id=%s user_message_id=%s elapsed_ms=%s",
            self.user_id,
            session.id,
            user_message.id,
            int((perf_counter() - started) * 1000),
        )

        delay_seconds = parse_delay_seconds(content)
        if delay_seconds:
            reminder_content = build_reminder_message(content)
            schedule_delayed_message(self.user_id, persona.id, reminder_content, delay_seconds)
            perf_logger.info(
                "scheduled_reminder_created user_id=%s persona_id=%s user_message_id=%s delay_seconds=%s",
                self.user_id,
                persona.id,
                user_message.id,
                delay_seconds,
            )

        memory_started = perf_counter()
        for event in extract_memory_events(self.db, self.user_id, persona.id, content):
            if event.confirmed:
                self.memory_service.index_event(event)
        affinity_score = adjust_affinity(self.db, self.user_id, persona, content)
        memory_block = memory_context(self.db, self.user_id, persona.id)
        semantic_memory = self.memory_service.recall_text(self.user_id, persona.id, content)
        if semantic_memory:
            memory_block += "\n【语义记忆】\n" + semantic_memory
        summary_block = self.summary_service.latest_summary_text(session.id)
        perf_logger.info(
            "chat_perf stage=memory_context_ready user_id=%s session_id=%s user_message_id=%s stage_ms=%s elapsed_ms=%s memory_chars=%s summary_chars=%s",
            self.user_id,
            session.id,
            user_message.id,
            int((perf_counter() - memory_started) * 1000),
            int((perf_counter() - started) * 1000),
            len(memory_block),
            len(summary_block),
        )
        provider, client, model = self.llm_gateway.resolve_provider(
            data.provider,
            data.api_key,
            data.api_endpoint,
            data.model,
        )
        use_multimodal_image = is_image_message and self.llm_gateway.supports_vision(provider, model)
        use_multimodal_audio = is_voice_message and self.llm_gateway.supports_audio(provider, model)
        image_summary = None
        audio_summary = None
        if is_image_message and not use_multimodal_image:
            try:
                with acquire_llm_slot(self.user_id):
                    image_summary = self.llm_gateway.describe_image(data.media_url or "", content)
            except LLMConcurrencyError:
                image_summary = None
            except LLMGatewayError:
                image_summary = None
            except Exception:
                image_summary = None
        if is_voice_message and not use_multimodal_audio:
            try:
                audio_summary = self.llm_gateway.describe_audio(data.media_url or "", content)
                perf_logger.info(
                    "chat_perf stage=audio_fallback_completed user_id=%s session_id=%s user_message_id=%s chars=%s elapsed_ms=%s",
                    self.user_id,
                    session.id,
                    user_message.id,
                    len(audio_summary),
                    int((perf_counter() - started) * 1000),
                )
            except Exception as exc:
                logger.warning(
                    "audio_fallback_failed user_id=%s session_id=%s user_message_id=%s error=%s",
                    self.user_id,
                    session.id,
                    user_message.id,
                    exc,
                )
                audio_summary = None
        if image_summary or audio_summary:
            perf_logger.info(
                "chat_perf stage=media_summary_ready user_id=%s session_id=%s user_message_id=%s message_type=%s elapsed_ms=%s",
                self.user_id,
                session.id,
                user_message.id,
                data.message_type,
                int((perf_counter() - started) * 1000),
            )
        llm_messages = build_chat_messages(
            persona=persona,
            history=history,
            user_msg=content,
            memory_block=memory_block,
            affinity_block=affinity_instruction(affinity_score),
            summary_block=summary_block,
            media_url=data.media_url,
            message_type=data.message_type,
            image_summary=image_summary,
            audio_summary=audio_summary,
            use_multimodal_image=use_multimodal_image,
            use_multimodal_audio=use_multimodal_audio,
            roleplay=data.roleplay_mode,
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
            session_created=session_created,
            persona=persona,
            user_message=user_message,
            llm_messages=llm_messages,
            provider=provider,
            client=client,
            model=model,
            persona_mode=data.persona_mode,
            roleplay_mode=data.roleplay_mode,
            delay_seconds=None,
            affinity_score=affinity_score,
        )

    def build_queue_payload(self, data: ChatInput) -> tuple[dict[str, Any], QueuedChatResult]:
        started = perf_counter()
        prepared = self.prepare_user_message(data)
        prepared.user_message.status = "queued"
        self.db.commit()
        perf_logger.info(
            "chat_perf stage=queue_payload_built user_id=%s session_id=%s user_message_id=%s elapsed_ms=%s",
            self.user_id,
            prepared.session.id,
            prepared.user_message.id,
            int((perf_counter() - started) * 1000),
        )
        return build_chat_queue_payload(self.user_id, data, prepared)

    def complete_queued_message(self, payload: dict[str, Any]) -> ChatResult:
        started_total = perf_counter()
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
            .filter(Message.id == int(payload["user_message_id"]), Message.session_id == session.id)
            .first()
        )
        if not user_message:
            raise ChatServiceError(404, "用户消息不存在", "MESSAGE_NOT_FOUND")

        user_message.status = "generating"
        self.db.commit()
        provider, client, model = self.llm_gateway.resolve_provider(
            payload.get("provider"),
            payload.get("api_key"),
            payload.get("api_endpoint"),
            payload.get("model"),
        )
        prepared = PreparedChat(
            session=session,
            session_created=bool(payload.get("session_created")),
            persona=persona,
            user_message=user_message,
            llm_messages=list(payload["llm_messages"]),
            provider=provider,
            client=client,
            model=model,
            persona_mode=bool(payload.get("persona_mode", True)),
            roleplay_mode=bool(payload.get("roleplay_mode", False)),
            delay_seconds=payload.get("delay_seconds"),
            affinity_score=payload.get("affinity_score"),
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
            self.mark_message_failed(user_message.id)
            raise ChatServiceError(503, exc.message, exc.code) from exc
        except LLMGatewayError as exc:
            status = "error"
            log_llm_request(self.db, self.user_id, prepared, status, int((perf_counter() - started) * 1000))
            self.mark_message_failed(user_message.id)
            raise ChatServiceError(502, exc.message, exc.code) from exc
        except Exception as exc:
            status = "error"
            log_llm_request(self.db, self.user_id, prepared, status, int((perf_counter() - started) * 1000))
            self.mark_message_failed(user_message.id)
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
        user_message.status = "sent"
        self.db.commit()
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
        )

    def mark_message_failed(self, message_id: int) -> None:
        message = self.db.query(Message).filter(Message.id == message_id).first()
        if not message:
            return
        message.status = "failed"
        self.db.commit()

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
        self.db.commit()
        self.db.refresh(user_message)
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
        return content[:20]

    def save_assistant_reply(self, prepared: PreparedChat, reply: str) -> tuple[int | None, str, str, str | None]:
        if not reply.strip():
            return None, reply, "text", None
        reply = clean_chat_mode_reply(reply, prepared)
        filtered = filter_content(reply, self.user_id, prepared.persona.id)["content"]
        transfer_payload = self._extract_ai_transfer_payload(filtered)
        if transfer_payload:
            message = Message(
                session_id=prepared.session.id,
                role="ai",
                content=json.dumps(transfer_payload, ensure_ascii=False),
                message_type="transfer",
                media_url=None,
                status="sent",
            )
            self.db.add(message)
            self.db.commit()
            self.db.refresh(message)
            if self.summary_service.message_window_needs_summary(prepared.session.id):
                self.summary_service.refresh_summary(prepared.session.id)
            return message.id, message.content, "transfer", None

        voice_payload = self._extract_ai_voice_payload(filtered)
        if voice_payload:
            voice_text = voice_payload["text"]
            voice_id = self._resolve_ai_voice_id(prepared.persona, voice_payload.get("voice_id"))
            media_url = self._synthesize_ai_voice(voice_text, voice_id)
            message = Message(
                session_id=prepared.session.id,
                role="ai",
                content=voice_text,
                message_type="voice",
                media_url=media_url,
                status="sent",
            )
            self.db.add(message)
            self.db.commit()
            self.db.refresh(message)
            if self.summary_service.message_window_needs_summary(prepared.session.id):
                self.summary_service.refresh_summary(prepared.session.id)
            return message.id, message.content, "voice", message.media_url

        sticker = resolve_sticker_reply(filtered, prepared.persona)
        message = Message(
            session_id=prepared.session.id,
            role="ai",
            content=sticker.content,
            message_type=sticker.message_type,
            media_url=sticker.media_url,
            status="sent",
        )
        self.db.add(message)
        self.db.commit()
        self.db.refresh(message)
        if self.summary_service.message_window_needs_summary(prepared.session.id):
            self.summary_service.refresh_summary(prepared.session.id)
        return message.id, sticker.content, sticker.message_type, sticker.media_url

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

    def _synthesize_ai_voice(self, text: str, voice_id: str) -> str | None:
        try:
            return self.tts_gateway.synthesize(text=text, voice_id=voice_id)
        except TTSGatewayError:
            return None
        except Exception:
            return None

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
