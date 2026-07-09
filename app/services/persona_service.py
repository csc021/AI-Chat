from fastapi import HTTPException
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.models.models import (
    ActiveMessage,
    ChatSession,
    ConversationSummary,
    Favorite,
    MemoryEmbedding,
    MemoryEvent,
    Message,
    Persona,
    ScheduledTask,
    UserPersonaAffinity,
)
from app.schemas import PersonaCreate, PersonaResponse
from app.domain.content_filter import check_public_figure
from app.domain.memory_affinity import get_or_create_affinity, sync_layer0
from app.domain.persona_analyzer import analyze_chat_log
from app.infra.persona_avatar import save_avatar
from app.parsers.persona_files import parse_file
from app.actor.preset_personas import get_all_presets, get_preset
from app.domain.sensitive_detector import detect_and_redact, has_blocked_content


MAX_FILE_SIZE = 10 * 1024 * 1024
MAX_PRESET_CUSTOM_FIELD_LEN = 80

GENDERED_RELATION_TERMS: dict[str, str] = {
    "妈妈": "女",
    "母亲": "女",
    "妈": "女",
    "奶奶": "女",
    "姥姥": "女",
    "外婆": "女",
    "姑姑": "女",
    "阿姨": "女",
    "姨妈": "女",
    "姐姐": "女",
    "妹妹": "女",
    "女友": "女",
    "老婆": "女",
    "爸爸": "男",
    "父亲": "男",
    "爸": "男",
    "爷爷": "男",
    "姥爷": "男",
    "外公": "男",
    "叔叔": "男",
    "伯伯": "男",
    "舅舅": "男",
    "哥哥": "男",
    "弟弟": "男",
    "男友": "男",
    "老公": "男",
}

FIXED_GENDER_PRESETS: dict[str, str] = {
    "preset_1": "女",
}


class PersonaService:
    def __init__(self, db: Session, user_id: int):
        self.db = db
        self.user_id = user_id

    def list_presets(self):
        return get_all_presets()

    def create_from_preset(
        self,
        preset_id: str,
        name: str | None,
        gender: str | None = None,
        personality: str | None = None,
        avatar_content: bytes | None = None,
        avatar_filename: str | None = None,
    ) -> PersonaResponse:
        preset = get_preset(preset_id)
        if not preset:
            raise HTTPException(status_code=404, detail="预设角色不存在")

        display_name = name.strip() if name and name.strip() else preset["name"]
        persona_data = self._customize_preset_persona_data(
            preset=preset,
            display_name=display_name,
            gender=gender,
            personality=personality,
        )
        avatar_url = save_avatar(avatar_content, avatar_filename) if avatar_content else None
        persona = Persona(
            user_id=self.user_id,
            name=display_name,
            avatar=avatar_url,
            persona_data=persona_data,
            source_text=self._preset_source_text(preset["name"], persona_data.get("preset_customization") or {}),
            source_type="preset",
        )
        self.db.add(persona)
        self.db.commit()
        self.db.refresh(persona)
        affinity = get_or_create_affinity(self.db, self.user_id, persona)
        return self._to_response(persona, affinity_score=affinity.score if affinity else None)

    def create_persona(self, data: PersonaCreate) -> PersonaResponse:
        if not data.consent_agreed:
            raise HTTPException(
                status_code=400,
                detail="须确认已获得所有对话方的明示书面同意，方可上传其发言内容",
            )
        persona_data = self._analyze_text(data.name, data.chat_log_text)
        persona = Persona(
            user_id=self.user_id,
            name=data.name,
            avatar=data.avatar,
            persona_data=sync_layer0(persona_data),
            source_text=data.chat_log_text[:500],
            source_type="uploaded",
        )
        self.db.add(persona)
        self.db.commit()
        self.db.refresh(persona)
        return self._to_response(persona)

    def list_personas(self) -> list[PersonaResponse]:
        personas = (
            self.db.query(Persona)
            .filter(Persona.user_id == self.user_id)
            .order_by(Persona.created_at.desc())
            .all()
        )
        return [self._to_response(item, last_message=self._last_message_payload(item.id)) for item in personas]

    def get_persona(self, persona_id: int) -> PersonaResponse:
        persona = self._get_owned_persona(persona_id)
        affinity = get_or_create_affinity(self.db, self.user_id, persona)
        return self._to_response(persona, affinity_score=affinity.score if affinity else None)

    def update_persona(
        self,
        persona_id: int,
        name: str | None,
        avatar_content: bytes | None = None,
        avatar_filename: str | None = None,
    ) -> PersonaResponse:
        persona = self._get_owned_persona(persona_id)
        if name is not None and name.strip():
            persona.name = name.strip()
        if avatar_content:
            persona.avatar = save_avatar(avatar_content, avatar_filename)
        self.db.commit()
        self.db.refresh(persona)
        return self._to_response(persona)

    def upload_persona(
        self,
        name: str,
        content: bytes,
        filename: str,
        avatar: str | None,
        consent_agreed: bool,
        avatar_content: bytes | None = None,
        avatar_filename: str | None = None,
    ) -> PersonaResponse:
        if not consent_agreed:
            raise HTTPException(
                status_code=400,
                detail="须确认已获得所有对话方的明示书面同意，方可上传其发言内容",
            )
        if len(content) > MAX_FILE_SIZE:
            raise HTTPException(status_code=413, detail="文件过大，最大支持 10MB")

        text = parse_file(content, filename)
        persona_data = self._analyze_text(name, text)
        persona = Persona(
            user_id=self.user_id,
            name=name,
            avatar=save_avatar(avatar_content, avatar_filename) if avatar_content else avatar,
            persona_data=sync_layer0(persona_data),
            source_text=text[:500],
            source_type="uploaded",
        )
        self.db.add(persona)
        self.db.commit()
        self.db.refresh(persona)
        return self._to_response(persona)

    def delete_persona(self, persona_id: int) -> None:
        persona = self._get_owned_persona(persona_id)
        session_ids = [
            item.id
            for item in self.db.query(ChatSession.id)
            .filter(ChatSession.persona_id == persona_id, ChatSession.user_id == self.user_id)
            .all()
        ]
        if session_ids:
            message_ids = [
                item.id
                for item in self.db.query(Message.id).filter(Message.session_id.in_(session_ids)).all()
            ]
            favorite_filters = [Favorite.chat_id.in_(session_ids)]
            if message_ids:
                favorite_filters.append(Favorite.message_id.in_(message_ids))
            self.db.query(Favorite).filter(
                Favorite.user_id == self.user_id,
                or_(*favorite_filters),
            ).delete(synchronize_session=False)
            self.db.query(ConversationSummary).filter(
                ConversationSummary.session_id.in_(session_ids)
            ).delete(synchronize_session=False)
            self.db.query(Message).filter(Message.session_id.in_(session_ids)).delete(synchronize_session=False)
            self.db.query(ChatSession).filter(ChatSession.id.in_(session_ids)).delete(synchronize_session=False)

        self.db.query(ScheduledTask).filter(ScheduledTask.persona_id == persona_id, ScheduledTask.user_id == self.user_id).delete(synchronize_session=False)
        self.db.query(MemoryEmbedding).filter(MemoryEmbedding.persona_id == persona_id, MemoryEmbedding.user_id == self.user_id).delete(synchronize_session=False)
        self.db.query(MemoryEvent).filter(MemoryEvent.persona_id == persona_id, MemoryEvent.user_id == self.user_id).delete(synchronize_session=False)
        self.db.query(ActiveMessage).filter(ActiveMessage.persona_id == persona_id, ActiveMessage.user_id == self.user_id).delete(synchronize_session=False)
        self.db.query(UserPersonaAffinity).filter(UserPersonaAffinity.persona_id == persona_id, UserPersonaAffinity.user_id == self.user_id).delete(synchronize_session=False)
        self.db.flush()
        self.db.delete(persona)
        self.db.commit()

    def _analyze_text(self, name: str, text: str) -> dict:
        is_public, reason = check_public_figure(name)
        if is_public and reason:
            raise HTTPException(status_code=403, detail=reason)
        if has_blocked_content(text):
            raise HTTPException(
                status_code=400,
                detail="检测到高危敏感信息（身份证号+姓名组合），已拦截上传。请先手动删除相关敏感信息后重试。",
            )
        redacted_text, _ = detect_and_redact(text)
        try:
            return analyze_chat_log(redacted_text, name)
        except Exception as exc:
            raise HTTPException(status_code=502, detail=f"人格分析失败: {exc}") from exc

    def _customize_preset_persona_data(
        self,
        *,
        preset: dict,
        display_name: str,
        gender: str | None,
        personality: str | None,
    ) -> dict:
        persona_data = sync_layer0(preset["persona_data"])
        identity = dict(persona_data.get("layer1_identity") or {})
        speech = dict(persona_data.get("layer2_speech_style") or {})
        emotion = dict(persona_data.get("layer3_social_emotion") or {})
        rules = list(persona_data.get("layer0_hard_rules") or [])

        identity["name"] = display_name

        fixed_gender = self._fixed_gender_for_preset(preset["id"], display_name)
        custom_gender = self._clean_custom_field(gender)
        effective_gender = fixed_gender or custom_gender
        if effective_gender:
            identity["gender"] = effective_gender
            if fixed_gender:
                rules.append(
                    f"你的性别/亲属身份由预设或称谓固定为「{effective_gender}」，不得被用户改成其他性别。"
                )
            else:
                rules.append(f"用户创建角色时设定你的性别为「{effective_gender}」，后续对话必须保持一致。")

        custom_personality = self._clean_custom_field(personality)
        if custom_personality:
            emotion["user_custom_personality"] = custom_personality
            base_tendency = emotion.get("interpersonal_tendency", "")
            emotion["interpersonal_tendency"] = (
                f"{base_tendency}；用户补充性格：{custom_personality}"
                if base_tendency
                else custom_personality
            )
            rules.append(f"用户创建角色时补充的性格设定：{custom_personality}。在不违反关系身份和硬规则的前提下优先体现。")

        speech["how_they_call_themselves"] = speech.get("how_they_call_themselves") or display_name
        persona_data["layer1_identity"] = identity
        persona_data["layer2_speech_style"] = speech
        persona_data["layer3_social_emotion"] = emotion
        persona_data["layer0_hard_rules"] = self._dedupe_rules(rules)
        persona_data["preset_customization"] = {
            "gender": effective_gender,
            "gender_locked": fixed_gender is not None,
            "personality": custom_personality,
        }
        return persona_data

    def _fixed_gender_for_preset(self, preset_id: str, display_name: str) -> str | None:
        if preset_id in FIXED_GENDER_PRESETS:
            return FIXED_GENDER_PRESETS[preset_id]
        for term, gender in GENDERED_RELATION_TERMS.items():
            if term in display_name:
                return gender
        return None

    def _clean_custom_field(self, value: str | None) -> str | None:
        clean = (value or "").strip()
        if not clean:
            return None
        return clean[:MAX_PRESET_CUSTOM_FIELD_LEN]

    def _dedupe_rules(self, rules: list) -> list[str]:
        deduped: list[str] = []
        for rule in rules:
            text = str(rule).strip()
            if text and text not in deduped:
                deduped.append(text)
        return deduped

    def _preset_source_text(self, preset_name: str, customization: dict) -> str:
        parts = [f"从预设「{preset_name}」创建"]
        gender = customization.get("gender")
        personality = customization.get("personality")
        if gender:
            parts.append(f"性别：{gender}")
        if personality:
            parts.append(f"性格：{personality}")
        return "；".join(parts)

    def _get_owned_persona(self, persona_id: int) -> Persona:
        persona = self.db.query(Persona).filter(
            Persona.id == persona_id,
            Persona.user_id == self.user_id,
        ).first()
        if not persona:
            raise HTTPException(status_code=404, detail="角色不存在")
        return persona

    def _last_message_payload(self, persona_id: int) -> dict | None:
        last_message = (
            self.db.query(Message)
            .join(ChatSession, Message.session_id == ChatSession.id)
            .filter(ChatSession.user_id == self.user_id, ChatSession.persona_id == persona_id)
            .order_by(Message.created_at.desc(), Message.id.desc())
            .first()
        )
        if not last_message:
            return None
        return {
            "content": last_message.content,
            "message_type": last_message.message_type or "text",
            "media_url": last_message.media_url,
            "sender_type": "assistant" if last_message.role == "ai" else last_message.role,
            "created_at": last_message.created_at.isoformat(),
        }

    def _to_response(
        self,
        persona: Persona,
        affinity_score: int | None = None,
        last_message: dict | None = None,
    ) -> PersonaResponse:
        return PersonaResponse(
            id=persona.id,
            name=persona.name,
            avatar=persona.avatar,
            persona_data=persona.persona_data,
            created_at=persona.created_at.isoformat(),
            source_type=persona.source_type or "uploaded",
            affinity_score=affinity_score,
            last_message=last_message,
        )
