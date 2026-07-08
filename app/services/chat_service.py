"""Chat orchestration shared by HTTP and WebSocket routes."""

from __future__ import annotations

from dataclasses import dataclass
import re
from time import perf_counter
from typing import Any, Iterable

from sqlalchemy.orm import Session

from app.models.models import ChatSession, LlmRequestLog, Message, Persona
from app.services.conversation_summary import ConversationSummaryService
from app.services.content_filter import filter_content, strip_invisible_text
from app.services.llm_gateway import LLMGateway, LLMGatewayError
from app.services.memory_affinity import (
    adjust_affinity,
    affinity_instruction,
    extract_memory_events,
    memory_context,
    parse_delay_seconds,
    schedule_delayed_message,
)
from app.services.memory_service import MemoryService
from app.services.prompt_engine import build_chat_messages
from app.services.sticker_service import resolve_sticker_reply


@dataclass
class ChatInput:
    persona_id: int
    message: str
    session_id: int | None = None
    message_type: str = "text"
    media_url: str | None = None
    persona_mode: bool = True
    roleplay_mode: bool = False
    provider: str | None = None
    api_key: str | None = None
    api_endpoint: str | None = None
    model: str | None = None
    client_message_id: str | None = None


@dataclass
class PreparedChat:
    session: ChatSession
    session_created: bool
    persona: Persona
    user_message: Message
    llm_messages: list[dict]
    provider: str
    client: Any
    model: str
    persona_mode: bool
    roleplay_mode: bool
    delay_seconds: int | None
    affinity_score: int | None


@dataclass
class ChatResult:
    session_id: int
    reply: str
    persona_name: str
    message_id: int | None
    message_type: str
    media_url: str | None
    affinity_score: int | None


class ChatServiceError(Exception):
    def __init__(self, status_code: int, detail: str, code: str = "CHAT_ERROR") -> None:
        super().__init__(detail)
        self.status_code = status_code
        self.detail = detail
        self.code = code


class ChatService:
    def __init__(self, db: Session, user_id: int) -> None:
        self.db = db
        self.user_id = user_id
        self.llm_gateway = LLMGateway()
        self.memory_service = MemoryService(db)
        self.summary_service = ConversationSummaryService(db)

    def prepare_user_message(self, data: ChatInput) -> PreparedChat:
        content = data.message.strip()
        is_image_message = data.message_type == "image" and bool(data.media_url)
        if not content and not is_image_message:
            raise ChatServiceError(400, "消息内容不能为空", "EMPTY_MESSAGE")

        persona = (
            self.db.query(Persona)
            .filter(Persona.id == data.persona_id, Persona.user_id == self.user_id)
            .first()
        )
        if not persona:
            raise ChatServiceError(404, "人格角色不存在", "PERSONA_NOT_FOUND")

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
                title=content[:20],
            )
            self.db.add(session)
            self.db.commit()
            self.db.refresh(session)
            session_created = True

        history = (
            self.db.query(Message)
            .filter(Message.session_id == session.id)
            .order_by(Message.created_at, Message.id)
            .all()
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

        for event in extract_memory_events(self.db, self.user_id, persona.id, content):
            if event.confirmed:
                self.memory_service.index_event(event)
        affinity_score = adjust_affinity(self.db, self.user_id, persona, content)
        delay_seconds = parse_delay_seconds(content)
        memory_block = memory_context(self.db, self.user_id, persona.id)
        semantic_memory = self.memory_service.recall_text(self.user_id, persona.id, content)
        if semantic_memory:
            memory_block += "\n【语义记忆】\n" + semantic_memory
        summary_block = self.summary_service.latest_summary_text(session.id)
        provider, client, model = self.llm_gateway.resolve_provider(
            data.provider,
            data.api_key,
            data.api_endpoint,
            data.model,
        )
        use_multimodal_image = is_image_message and self.llm_gateway.supports_vision(provider, model)
        image_summary = None
        if is_image_message and not use_multimodal_image:
            try:
                image_summary = self.llm_gateway.describe_image(data.media_url or "", content)
            except LLMGatewayError:
                image_summary = None
            except Exception:
                image_summary = None
        llm_messages = build_chat_messages(
            persona=persona,
            history=history,
            user_msg=content,
            memory_block=memory_block,
            affinity_block=affinity_instruction(affinity_score),
            summary_block=summary_block,
            media_url=data.media_url,
            image_summary=image_summary,
            use_multimodal_image=use_multimodal_image,
            roleplay=data.roleplay_mode,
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
            delay_seconds=delay_seconds,
            affinity_score=affinity_score,
        )

    def send_message(self, data: ChatInput) -> ChatResult:
        prepared = self.prepare_user_message(data)
        reply_parts: list[str] = []
        if not prepared.persona_mode:
            reply_parts.append("【提示：当前对话由 AI 模拟生成，非真实人类参与】\n\n")

        started = perf_counter()
        status = "ok"
        usage: dict[str, int | None] = {"prompt_tokens": None, "completion_tokens": None, "latency_ms": None}
        try:
            reply, usage = self.llm_gateway.chat(
                prepared.llm_messages,
                provider=prepared.provider,
                client=prepared.client,
                model=prepared.model,
            )
            reply_parts.append(self._clean_chat_mode_reply(reply, prepared))
        except LLMGatewayError as exc:
            status = "error"
            self._log_llm_request(prepared, status, int((perf_counter() - started) * 1000))
            raise ChatServiceError(502, exc.message, exc.code) from exc
        except Exception as exc:
            status = "error"
            self._log_llm_request(prepared, status, int((perf_counter() - started) * 1000))
            raise ChatServiceError(502, f"LLM 调用失败: {exc}", "LLM_FAILED") from exc

        latency_ms = usage.get("latency_ms") or int((perf_counter() - started) * 1000)
        self._log_llm_request(
            prepared,
            status,
            latency_ms,
            usage.get("prompt_tokens"),
            usage.get("completion_tokens"),
        )
        message_id, reply, message_type, media_url = self.save_assistant_reply(prepared, "".join(reply_parts))
        return ChatResult(
            session_id=prepared.session.id,
            reply=reply,
            persona_name=prepared.persona.name,
            message_id=message_id,
            message_type=message_type,
            media_url=media_url,
            affinity_score=prepared.affinity_score,
        )

    def stream_reply(self, prepared: PreparedChat) -> Iterable[str]:
        if not prepared.persona_mode:
            yield "【提示：当前对话由 AI 模拟生成，非真实人类参与】\n\n"
        if prepared.roleplay_mode:
            yield from self.llm_gateway.stream_chat(
                prepared.llm_messages,
                provider=prepared.provider,
                client=prepared.client,
                model=prepared.model,
            )
            return

        full_reply: list[str] = []
        for delta in self.llm_gateway.stream_chat(
            prepared.llm_messages,
            provider=prepared.provider,
            client=prepared.client,
            model=prepared.model,
        ):
            full_reply.append(delta)
        cleaned = self._clean_chat_mode_reply("".join(full_reply), prepared)
        if cleaned:
            yield cleaned

    def save_assistant_reply(self, prepared: PreparedChat, reply: str) -> tuple[int | None, str, str, str | None]:
        if not reply.strip():
            return None, reply, "text", None
        reply = self._clean_chat_mode_reply(reply, prepared)
        filtered = filter_content(reply, self.user_id, prepared.persona.id)["content"]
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
        if prepared.delay_seconds:
            schedule_delayed_message(
                self.user_id,
                prepared.persona.id,
                sticker.content,
                prepared.delay_seconds,
            )
        if self.summary_service.message_window_needs_summary(prepared.session.id):
            self.summary_service.refresh_summary(prepared.session.id)
        return message.id, sticker.content, sticker.message_type, sticker.media_url

    def _log_llm_request(
        self,
        prepared: PreparedChat,
        status: str,
        latency_ms: int,
        prompt_tokens: int | None = None,
        completion_tokens: int | None = None,
    ) -> None:
        try:
            self.db.add(
                LlmRequestLog(
                    user_id=self.user_id,
                    provider=prepared.provider,
                    model=prepared.model,
                    prompt_tokens=prompt_tokens,
                    completion_tokens=completion_tokens,
                    latency_ms=latency_ms,
                    status=status,
                )
            )
            self.db.commit()
        except Exception:
            self.db.rollback()

    @staticmethod
    def _clean_chat_mode_reply(reply: str, prepared: PreparedChat) -> str:
        reply = strip_invisible_text(reply)
        if prepared.roleplay_mode:
            return reply
        cleaned = reply
        cleaned = re.sub(r"（[^）]*(?:皱眉|沉默|叹气|看|笑|点头|摇头|走|坐|站|低头|抬头|语气|冷淡|温柔|轻轻|慢慢)[^）]*）", "", cleaned)
        cleaned = re.sub(r"\([^)]*(?:皱眉|沉默|叹气|看|笑|点头|摇头|走|坐|站|低头|抬头|语气|冷淡|温柔|轻轻|慢慢)[^)]*\)", "", cleaned)
        cleaned = re.sub(r"【[^】]*(?:皱眉|沉默|叹气|看|笑|点头|摇头|走|坐|站|低头|抬头|语气|冷淡|温柔|轻轻|慢慢)[^】]*】", "", cleaned)
        cleaned = re.sub(r"\*[^*]*(?:皱眉|沉默|叹气|看|笑|点头|摇头|走|坐|站|低头|抬头|语气|冷淡|温柔|轻轻|慢慢)[^*]*\*", "", cleaned)
        return cleaned.strip()
