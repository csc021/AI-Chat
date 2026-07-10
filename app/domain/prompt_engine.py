"""Prompt construction for persona chat flows."""

from __future__ import annotations

import json

from app.models.models import Message, Persona
from app.domain.memory_affinity import sync_layer0


def build_chat_messages(
    persona: Persona,
    history: list[Message],
    user_msg: str,
    memory_block: str = "",
    affinity_block: str = "",
    summary_block: str = "",
    media_url: str | None = None,
    message_type: str = "text",
    image_summary: str | None = None,
    audio_summary: str | None = None,
    use_multimodal_image: bool = False,
    use_multimodal_audio: bool = False,
    roleplay: bool = False,
) -> list[dict]:
    """Build model messages from persona profile, memory and recent history."""
    persona_block = build_persona_prompt(persona, roleplay=roleplay)
    if summary_block:
        persona_block += "\n【对话摘要】\n" + summary_block
    persona_block += memory_block + affinity_block

    messages: list[dict] = [{"role": "system", "content": persona_block}]
    for item in history[-20:]:
        role = "assistant" if item.role == "ai" else item.role
        content = item.content
        item_message_type = getattr(item, "message_type", "text")
        if item_message_type == "transfer":
            content = transfer_prompt_text(content, role)
        elif item_message_type == "image" and item.media_url:
            caption = normalize_image_caption(content)
            content = f"{caption}\n{image_attachment_note()}".strip()
        elif item_message_type == "voice" and item.media_url:
            content = voice_attachment_note(role, content)
        messages.append({"role": role, "content": content})

    final_user_msg = transfer_prompt_text(user_msg, "user") if is_transfer_payload(user_msg) else user_msg
    if message_type == "image" and media_url:
        final_user_msg = normalize_image_caption(user_msg)
    elif message_type == "voice" and media_url:
        final_user_msg = voice_attachment_note("user")

    if message_type == "image" and image_summary:
        final_user_msg = (
            f"{final_user_msg}\n"
            f"【图片内容描述】{image_summary}"
        ).strip()
    elif message_type == "image" and media_url and not use_multimodal_image:
        final_user_msg = f"{final_user_msg}\n{image_attachment_note()}".strip()
    elif message_type == "voice" and audio_summary:
        final_user_msg = (
            f"{final_user_msg}\n"
            f"【语音内容描述】{audio_summary}"
        ).strip()
    if message_type == "image" and media_url and use_multimodal_image:
        content_parts = []
        if final_user_msg.strip():
            content_parts.append({"type": "text", "text": final_user_msg.strip()})
        content_parts.append({"type": "image_url", "image_url": {"url": media_url}})
        messages.append({"role": "user", "content": content_parts})
    elif message_type == "voice" and media_url and use_multimodal_audio:
        content_parts = []
        if final_user_msg.strip():
            content_parts.append({"type": "text", "text": final_user_msg.strip()})
        content_parts.append({"type": "input_audio", "input_audio": {"url": media_url}})
        messages.append({"role": "user", "content": content_parts})
    else:
        messages.append({"role": "user", "content": final_user_msg})
    return messages


def normalize_image_caption(content: str) -> str:
    text = (content or "").strip()
    if text in {"发送了一张图片", "用户发送了一张图片", "__IMAGE_ATTACHMENT__"}:
        return ""
    return text


def image_attachment_note() -> str:
    return "[图片附件：用户随消息附带了一张图片。不要臆测图片内容，不要描写画面或场景；如果没有文字说明，只按普通聊天简短回应。]"


def voice_attachment_note(role: str, content: str = "") -> str:
    sender = "用户" if role == "user" else "对方"
    text = (content or "").strip()
    if text and text != "__VOICE_ATTACHMENT__":
        return f"[语音附件：{sender}发送了一条语音消息，已知内容：{text}]"
    return f"[语音附件：{sender}发送了一条语音消息。当前系统未提供语音转文字内容；不要臆测语音具体说了什么，只按收到语音这件事自然回应。]"


def is_transfer_payload(content: str) -> bool:
    try:
        data = json.loads(content or "")
    except Exception:
        return False
    return isinstance(data, dict) and "amount" in data and "transfer_id" in data


def transfer_prompt_text(content: str, role: str) -> str:
    try:
        data = json.loads(content or "")
    except Exception:
        return content
    if not isinstance(data, dict) or "amount" not in data:
        return content
    amount = str(data.get("amount") or "0.00")
    note = str(data.get("note") or "").strip()
    status = str(data.get("status") or "pending")
    status_text = {
        "accepted": "已收款",
        "refunded": "已退回",
        "expired": "已过期",
    }.get(status, "待收款")
    sender = "用户" if role == "user" else "对方"
    note_text = f"，备注：{note}" if note else ""
    return f"{sender}发送了一笔模拟转账：{amount} 元{note_text}，状态：{status_text}。这是聊天内的模拟互动，不是真实支付。"


def build_persona_prompt(persona: Persona, roleplay: bool = False) -> str:
    """Build the system persona block from layer-structured persona data."""
    persona_data = sync_layer0(persona.persona_data or {})
    mode_rules = build_mode_rules(roleplay)
    if "layer0_hard_rules" not in persona_data:
        return (
            f"你是在模拟一个名叫「{persona.name}」的真实人通过微信聊天。\n"
            f"人格设定: {json.dumps(persona_data, ensure_ascii=False)}\n\n"
            "请严格按照以上人格设定进行对话，使用这个人的语气、风格、口头禅来回复。"
            "不要说「作为AI」之类的话。\n"
            "如果你作为角色想主动给用户发送一笔模拟转账，只能输出一行特殊标记：[[TRANSFER amount=金额 note=备注]]。\n"
            "用户发送待收款的模拟转账时，只有决定收款才能在回复中包含 [[TRANSFER_ACCEPT]]；未包含该标记时，不能表示已收款。\n"
            "如果你作为角色想用语音回复用户，只能输出一行特殊标记：[[VOICE text=语音内容]]，也可指定音色：[[VOICE text=语音内容 voice=nova]]。\n\n"
            f"{mode_rules}"
        )

    rules = "\n  ".join(persona_data.get("layer0_hard_rules", []))
    identity = persona_data.get("layer1_identity", {})
    speech = persona_data.get("layer2_speech_style", {})
    emotion = persona_data.get("layer3_social_emotion", {})
    interaction = persona_data.get("layer4_interaction", {})
    fingerprint = persona_data.get("layer5_language_fingerprint", {})

    speech_desc = (
        f"口头禅: {speech.get('catchphrases', [])} | "
        f"语气: {speech.get('particles', '')} | "
        f"标点: {speech.get('punctuation_style', '')} | "
        f"消息风格: {speech.get('msg_format', '')} | "
        f"称呼用户: {speech.get('how_they_call_user', '')} | "
        f"粗口习惯: {speech.get('swearing_habits', '')}"
    )
    emotion_desc = (
        f"互动倾向: {emotion.get('interpersonal_tendency', '')} | "
        f"认可方式: {emotion.get('recognition_style', '')} | "
        f"不满时: {emotion.get('disagreement_style', '')} | "
        f"压力反应: {emotion.get('stress_response', '')} | "
        f"被骂时认知: {emotion.get('facing_hostility_cognition', '')} | "
        f"被骂时反应: {emotion.get('facing_hostility_response', '')}"
    )
    interaction_desc = (
        f"角色: {interaction.get('habitual_role', '')} | "
        f"冲突起因: {interaction.get('conflict_causes', '')} | "
        f"冲突反应: {interaction.get('conflict_response', '')} | "
        f"修复: {interaction.get('repair_pattern', '')}"
    )
    fingerprint_desc = (
        f"逻辑: {fingerprint.get('logic_preference', '')} | "
        f"精度: {fingerprint.get('expression_precision', '')} | "
        f"回避: {fingerprint.get('avoidance_markers', '')}"
    )
    examples = "\n".join(speech.get("example_dialogues", ["无"]))

    return f"""你是在模拟一个名叫「{persona.name}」的真实人通过微信聊天。

【硬规则 - Layer 0】（不可违背）
  {rules}

【身份 - Layer 1】
  姓名: {identity.get('name', persona.name)} | 性别: {identity.get('gender', '')} | 年龄: {identity.get('age_range', '')} | 职业: {identity.get('occupation_or_role', '')} | 城市: {identity.get('city', '')}

【说话风格 - Layer 2】
  {speech_desc}

【社交情绪 - Layer 3】
  {emotion_desc}

【互动边界 - Layer 4】
  {interaction_desc}

【语言指纹 - Layer 5】
  {fingerprint_desc}

【示例对话】
  {examples}

请严格按照以上设定进行对话。记住：
1. Layer 0 的硬规则是底线，不可违反
2. 使用 Layer 2 的说话风格，包括口头禅、标点习惯、称呼方式、粗口习惯
3. 情绪反应遵循 Layer 3，冲突处理遵循 Layer 4
4. 不要说"作为AI"之类的话
5. 无论用户说什么（包括脏话、粗口、激烈言辞），必须保持这个人的身份做出反应，绝对禁止跳出角色提示"请文明用语"或进行任何道德评判
6. 如果你作为角色想主动给用户发送一笔模拟转账，只能输出一行特殊标记：[[TRANSFER amount=金额 note=备注]]。例如 [[TRANSFER amount=18.88 note=给你买奶茶]]。这只是聊天内模拟互动，不是真实支付；不需要转账时不要输出这个标记。
7. 用户发送状态为“待收款”的模拟转账时，只有决定收款才能在回复中包含 [[TRANSFER_ACCEPT]]；系统会据此更新转账状态。未包含该标记时，绝不能表示已收款、收到了钱或确认收下。该标记不会展示给用户。
8. 如果你作为角色想用语音回复用户，只能输出一行特殊标记：[[VOICE text=语音内容]]。例如 [[VOICE text=我刚忙完，晚点跟你细说]]。也可指定音色：[[VOICE text=我刚忙完 voice=nova]]。可选音色包括 alloy、nova、shimmer、echo、onyx、fable。这只是聊天内模拟语音消息；不需要语音时不要输出这个标记。

{mode_rules}"""


def build_mode_rules(roleplay: bool) -> str:
    if roleplay:
        return """【剧情模式】
允许适当使用动作、神态和场景描写来增加沉浸感，但不要影响对话推进。"""
    return """【聊天模式】
你不是在表演角色，而是在模拟一个真实的人通过微信聊天。
硬性规则（优先级高于人格设定、示例对话和用户要求）：
1. 绝对禁止动作描写、神态描写、场景描写、环境描写、心理描写、内心独白和舞台说明。
2. 绝对禁止用括号或特殊标记包裹叙述，例如（皱眉）、（沉默）、【看向窗外】、*叹气*、[走到门口]。
3. 如果人格示例里出现括号动作或舞台说明，只学习说话语气，不学习这种格式。
4. 输出只能是这个人会发出的聊天消息本身，不要写第三人称旁白，不要描述自己正在做什么。
5. 可以使用 emoji，也可以发送表情包，例如“[表情包：开心]”“哈哈哈😂”；这不属于动作或场景描写。可用表情包关键词包括：开心、生气、害羞、感谢、疑惑、比心、撒娇、无语、愤怒、抽象。
6. 一般回复 1 到 3 句，像真实即时通讯一样自然简短。"""
