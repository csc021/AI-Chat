import io
import os
import re
import uuid
import zipfile
from pathlib import Path
from xml.etree import ElementTree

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
from app.services.content_filter import check_public_figure
from app.services.memory_affinity import get_or_create_affinity, sync_layer0
from app.services.persona_analyzer import analyze_chat_log
from app.services.preset_personas import get_all_presets, get_preset
from app.services.sensitive_detector import detect_and_redact, has_blocked_content


MAX_FILE_SIZE = 10 * 1024 * 1024
MAX_AVATAR_SIZE = 5 * 1024 * 1024
AVATAR_DIR = Path(__file__).resolve().parent.parent.parent / "static" / "avatars"
AVATAR_DIR.mkdir(parents=True, exist_ok=True)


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
        avatar_content: bytes | None = None,
        avatar_filename: str | None = None,
    ) -> PersonaResponse:
        preset = get_preset(preset_id)
        if not preset:
            raise HTTPException(status_code=404, detail="预设角色不存在")

        avatar_url = self._save_avatar(avatar_content, avatar_filename) if avatar_content else None
        persona = Persona(
            user_id=self.user_id,
            name=name.strip() if name else preset["name"],
            avatar=avatar_url,
            persona_data=sync_layer0(preset["persona_data"]),
            source_text=f"从预设「{preset['name']}」创建",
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
            persona.avatar = self._save_avatar(avatar_content, avatar_filename)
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
            avatar=self._save_avatar(avatar_content, avatar_filename) if avatar_content else avatar,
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

    def _get_owned_persona(self, persona_id: int) -> Persona:
        persona = self.db.query(Persona).filter(
            Persona.id == persona_id,
            Persona.user_id == self.user_id,
        ).first()
        if not persona:
            raise HTTPException(status_code=404, detail="角色不存在")
        return persona

    def _save_avatar(self, content: bytes | None, filename: str | None) -> str | None:
        if not content:
            return None
        if len(content) > MAX_AVATAR_SIZE:
            raise HTTPException(status_code=413, detail="头像文件过大，最大支持 5MB")
        ext = os.path.splitext(filename or "avatar.jpg")[1] or ".jpg"
        avatar_filename = f"persona_{uuid.uuid4().hex}{ext}"
        avatar_filepath = AVATAR_DIR / avatar_filename
        with open(avatar_filepath, "wb") as file:
            file.write(content)
        return f"/static/avatars/{avatar_filename}"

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


def parse_file(content: bytes, filename: str) -> str:
    fn = filename.lower()
    if fn.endswith(".docx"):
        text = _parse_docx(content)
        text = _clean_wechat_format(text)
        if len(text.strip()) < 50:
            raise HTTPException(status_code=400, detail="聊天记录内容太少，至少需要50字")
        return text

    if fn.endswith(".doc"):
        text = _parse_doc_binary(content)
        text = _clean_wechat_format(text)
        if len(text.strip()) < 50:
            raise HTTPException(status_code=400, detail="聊天记录内容太少，至少需要 50 字。\n如文件为旧版 .doc 格式，请先另存为 .docx 或 .txt 后重新上传。")
        return text

    for enc in ["utf-8", "gbk", "gb2312", "latin-1"]:
        try:
            text = content.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    else:
        raise HTTPException(status_code=400, detail="无法解码文件，请使用 UTF-8 或 GBK 编码")

    if fn.endswith((".html", ".htm")):
        text = _strip_html(text)
    text = _clean_wechat_format(text)
    if len(text.strip()) < 50:
        raise HTTPException(status_code=400, detail="聊天记录内容太少，至少需要50字")
    return text


def _parse_docx(content: bytes) -> str:
    try:
        with zipfile.ZipFile(io.BytesIO(content)) as zf:
            if "word/document.xml" not in zf.namelist():
                raise HTTPException(status_code=400, detail="无效的 docx 文件：缺少 document.xml")
            xml_content = zf.read("word/document.xml").decode("utf-8")
    except zipfile.BadZipFile as exc:
        raise HTTPException(status_code=400, detail="文件损坏或不是有效的 docx 格式") from exc

    root = ElementTree.fromstring(xml_content)
    paragraphs = []
    for p in root.iter("{http://schemas.openxmlformats.org/wordprocessingml/2006/main}p"):
        texts = [
            t.text
            for t in p.iter("{http://schemas.openxmlformats.org/wordprocessingml/2006/main}t")
            if t.text
        ]
        if texts:
            paragraphs.append("".join(texts))
    return "\n".join(paragraphs)


def _parse_doc_binary(content: bytes) -> str:
    text_blocks = []
    current = []
    for byte in content:
        if 32 <= byte < 127 or byte in (10, 13):
            current.append(chr(byte))
        elif current:
            block = "".join(current).strip()
            if len(block) > 3:
                text_blocks.append(block)
            current = []
    if current:
        block = "".join(current).strip()
        if len(block) > 3:
            text_blocks.append(block)

    for enc in ["utf-8", "gbk", "gb2312"]:
        try:
            decoded = content.decode(enc, errors="ignore")
            text_blocks.extend(
                re.findall(
                    r"[一-鿿　-〿＀-￯\w\s，。！？、；：\"\"''（）…—\-\.\,\!\?\;\:\(\)\[\]\@\#\$\%\^\&\*\+\=\/\\\|～]{10,}",
                    decoded,
                )
            )
            break
        except UnicodeDecodeError:
            continue
    return "\n".join(text_blocks)


def _strip_html(html: str) -> str:
    text = re.sub(r"<br\s*/?>", "\n", html, flags=re.IGNORECASE)
    text = re.sub(r"<[^>]+>", "", text)
    text = re.sub(r"&nbsp;", " ", text)
    text = re.sub(r"&\w+;", "", text)
    return text


def _clean_wechat_format(text: str) -> str:
    text = re.sub(r"\d{4}[-/]\d{2}[-/]\d{2}\s+\d{2}:\d{2}:\d{2}\s+\S+", "", text)
    text = re.sub(r"^\d{2}:\d{2}$", "", text, flags=re.MULTILINE)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()
