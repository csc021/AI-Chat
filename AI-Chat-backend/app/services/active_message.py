# AI 主动消息引擎
#
# 负责:
#   1. 扫描到期约定提醒 → 生成提醒消息
#   2. 扫描恋人关系角色 → 按概率生成主动问候
#   3. 调用 LLM 生成符合角色人设的消息
#
# 触发方式: 定时调用 generate_active_messages() 或通过 API 端点手动触发

import random
from datetime import datetime, timedelta, timezone
from sqlalchemy.orm import Session

from app.models.models import ActiveMessage, ChatSession, MemoryEvent, Message, Persona
from app.domain.content_filter import strip_invisible_text
from app.llm.providers import chat, PROVIDERS, DEFAULT_PROVIDER


# ===== 恋人关系关键词 =====
LOVER_KEYWORDS = [
    "恋人", "情侣", "男朋友", "女朋友", "老公", "老婆", "爱人",
    "丈夫", "妻子", "男友", "女友", "热恋", "交往", "恋爱",
    "boyfriend", "girlfriend", "lover", "dating", "romantic",
]


def _is_lover_relationship(persona_data: dict | None) -> bool:
    """检查角色人格数据中是否包含恋人关系标记"""
    if not persona_data:
        return False

    # 检查 layer5_relationship 字段
    relationship = persona_data.get("layer5_relationship", "")
    if isinstance(relationship, str):
        for kw in LOVER_KEYWORDS:
            if kw in relationship:
                return True

    # 也检查顶层 relationship 字段
    flat_relationship = persona_data.get("relationship", "")
    if isinstance(flat_relationship, str):
        for kw in LOVER_KEYWORDS:
            if kw in flat_relationship:
                return True

    identity = persona_data.get("layer1_identity", {})
    identity_relationship = identity.get("relationship_type", "") if isinstance(identity, dict) else ""
    if isinstance(identity_relationship, str):
        return any(kw in identity_relationship for kw in LOVER_KEYWORDS)

    return False


def _get_persona_name(persona_data: dict | None, fallback: str = "AI 角色") -> str:
    """从人格数据中提取角色名字"""
    if not persona_data:
        return fallback
    name = persona_data.get("name", "") or persona_data.get("character_name", "")
    return name if name else fallback


def _build_active_message_prompt(
    persona_name: str,
    persona_data: dict | None,
    trigger_type: str,
    memory_context: str = "",
    recent_messages: str = "",
) -> str:
    """构建生成主动消息的 system prompt"""

    relationship = ""
    personality = ""
    if persona_data:
        relationship = persona_data.get("layer5_relationship", "") or persona_data.get("relationship", "")
        personality = persona_data.get("layer3_personality", "") or persona_data.get("personality", "")

    trigger_desc = {
        "reminder": f"你记得和用户有关的一件事，现在适合自然提起。相关内容: {memory_context}",
        "delayed": f"用户之前拜托你在现在这个时间提醒他。提醒内容: {memory_context}",
        "lover_greeting": "你是用户的恋人，你想主动关心一下用户，发一条温暖、亲切的问候消息",
    }.get(trigger_type, "你想主动和用户说点什么")

    prompt = f"""你正在扮演一个名叫「{persona_name}」的人。

角色人设:
- 性格: {personality or "友好、温暖、关心用户"}
- 与用户的关系: {relationship or "朋友"}

现在需要你以角色的身份主动给用户发送一条消息。不要说自己是 AI、语言模型或助手。

{trigger_desc}

最近已经主动说过的话（只用于避免重复，不要复述）：
{recent_messages or "暂无"}

要求:
1. 严格以「{persona_name}」的口吻说话
2. 消息长度控制在 1-3 句话，像真实聊天一样自然简短
3. 不要出现"提醒你"、"通知你"等系统化用语，要像角色自己记得这件事后自然开口
4. 用口语化、生活化的语言
5. 不要加任何前缀、标签或角色名标注
6. 直接输出消息内容，不要有任何额外说明
7. 不要重复泛泛的“今天过得怎么样”“有没有想我”“记得照顾自己”等问候；必须结合当前触发原因或换一个具体、自然的话题

请你现在发送这条消息:"""

    return prompt


def generate_single_active_message(
    persona: Persona,
    trigger_type: str,
    memory_context: str = "",
    db: Session | None = None,
) -> str | None:
    """
    为单个角色生成一条主动消息。

    返回:
        生成的消息文本；失败返回 None
    """
    persona_name = _get_persona_name(persona.persona_data, persona.name)
    recent_messages = ""
    if db is not None:
        recent_messages = "\n".join(
            f"- {item.content}"
            for item in db.query(ActiveMessage)
            .filter(
                ActiveMessage.user_id == persona.user_id,
                ActiveMessage.persona_id == persona.id,
            )
            .order_by(ActiveMessage.created_at.desc(), ActiveMessage.id.desc())
            .limit(5)
            .all()
        )
    prompt = _build_active_message_prompt(
        persona_name=persona_name,
        persona_data=persona.persona_data,
        trigger_type=trigger_type,
        memory_context=memory_context,
        recent_messages=recent_messages,
    )

    messages = [{"role": "user", "content": prompt}]

    try:
        reply = chat(
            messages=messages,
            temperature=0.85,  # 稍高温度让消息更自然
            max_tokens=256,
            stream=False,
        )
        reply = strip_invisible_text(reply).strip('"').strip("'").strip()
        if not reply:
            return None

        # 保存到数据库
        if db is not None:
            msg = ActiveMessage(
                user_id=persona.user_id,
                persona_id=persona.id,
                content=reply,
                trigger_type=trigger_type,
            )
            db.add(msg)
            session = (
                db.query(ChatSession)
                .filter(
                    ChatSession.user_id == persona.user_id,
                    ChatSession.persona_id == persona.id,
                )
                .order_by(ChatSession.created_at.desc(), ChatSession.id.desc())
                .first()
            )
            chat_message = None
            if session is not None:
                chat_message = Message(
                    session_id=session.id,
                    user_id=persona.user_id,
                    role="ai",
                    content=reply,
                    status="sent",
                )
                db.add(chat_message)
            db.flush()
            db.commit()
            db.refresh(msg)
            _push_msg_ws(
                persona.user_id,
                msg.id,
                persona.id,
                reply,
                trigger_type,
                session.id if session is not None else None,
                chat_message.id if chat_message is not None else None,
            )

        return reply
    except Exception as e:
        print(f"[active_message] 生成失败 (persona_id={persona.id}, trigger={trigger_type}): {e}")
        return None


def generate_active_messages(db: Session) -> dict:
    """
    主入口: 扫描所有用户和角色，为符合条件的角色生成主动消息。

    返回统计信息:
        {"reminders_generated": N, "lover_greetings_generated": N, "errors": N}
    """
    stats = {"reminders_generated": 0, "lover_greetings_generated": 0, "errors": 0}
    now = datetime.now(timezone.utc)

    # ===== 1. 扫描到期约定提醒 =====
    try:
        due_reminders = (
            db.query(MemoryEvent)
            .filter(
                MemoryEvent.event_type == "key_event",
                MemoryEvent.event_time.isnot(None),
                MemoryEvent.event_time <= now,
                MemoryEvent.reminded_at.is_(None),
                MemoryEvent.confirmed == True,
            )
            .all()
        )

        # 按用户+角色分组去重
        processed_pairs = set()

        for reminder in due_reminders:
            pair_key = (reminder.user_id, reminder.persona_id)
            if pair_key in processed_pairs:
                continue

            # 检查是否已经为该提醒生成过消息（简单去重: 最近1小时内是否有同类型消息）
            recent = (
                db.query(ActiveMessage)
                .filter(
                    ActiveMessage.user_id == reminder.user_id,
                    ActiveMessage.persona_id == reminder.persona_id,
                    ActiveMessage.trigger_type == "reminder",
                    ActiveMessage.created_at >= now - timedelta(hours=1),
                )
                .first()
            )
            if recent:
                continue

            persona = db.query(Persona).filter(Persona.id == reminder.persona_id).first()
            if not persona:
                continue

            memory_context = f"{reminder.title}: {reminder.description or ''}"
            result = generate_single_active_message(
                persona=persona,
                trigger_type="reminder",
                memory_context=memory_context,
                db=db,
            )
            if result:
                reminder.reminded_at = now
                db.commit()
                stats["reminders_generated"] += 1
            else:
                stats["errors"] += 1

            processed_pairs.add(pair_key)

    except Exception as e:
        print(f"[active_message] 扫描提醒失败: {e}")
        stats["errors"] += 1

    # ===== 2. 扫描恋人关系 → 按概率生成问候 =====
    try:
        lover_personas = (
            db.query(Persona)
            .filter(Persona.persona_data.isnot(None))
            .all()
        )

        for persona in lover_personas:
            if not _is_lover_relationship(persona.persona_data):
                continue

            # 每次扫描有 50% 概率发送，冷却窗口避免连续打扰用户。
            if random.random() > 0.5:
                continue

            # 同一恋人 1 小时内最多主动问候一次。
            recent_lover = (
                db.query(ActiveMessage)
                .filter(
                    ActiveMessage.user_id == persona.user_id,
                    ActiveMessage.persona_id == persona.id,
                    ActiveMessage.trigger_type == "lover_greeting",
                    ActiveMessage.created_at >= now - timedelta(hours=1),
                )
                .first()
            )
            if recent_lover:
                continue

            result = generate_single_active_message(
                persona=persona,
                trigger_type="lover_greeting",
                db=db,
            )
            if result:
                stats["lover_greetings_generated"] += 1
            else:
                stats["errors"] += 1

    except Exception as e:
        print(f"[active_message] 扫描恋人关系失败: {e}")
        stats["errors"] += 1

    return stats


def _push_msg_ws(
    user_id: int,
    msg_id: int,
    persona_id: int,
    content: str,
    trigger_type: str,
    session_id: int | None = None,
    chat_message_id: int | None = None,
) -> None:
    from app.managers.connection_manager import push_active_message_nowait

    push_active_message_nowait(
        user_id,
        msg_id,
        persona_id,
        content,
        trigger_type,
        session_id,
        chat_message_id,
    )
