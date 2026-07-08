"""Prompt construction for persona chat flows."""

from __future__ import annotations

import json

from app.models.models import Message, Persona
from app.services.memory_affinity import sync_layer0


def build_chat_messages(
    persona: Persona,
    history: list[Message],
    user_msg: str,
    memory_block: str = "",
    affinity_block: str = "",
    summary_block: str = "",
    media_url: str | None = None,
    image_summary: str | None = None,
    use_multimodal_image: bool = False,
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
        if getattr(item, "message_type", "text") == "image" and item.media_url:
            caption = normalize_image_caption(content)
            content = f"{caption}\n{image_attachment_note()}".strip()
        messages.append({"role": role, "content": content})

    final_user_msg = normalize_image_caption(user_msg) if media_url else user_msg
    if image_summary:
        final_user_msg = (
            f"{final_user_msg}\n"
            f"【图片内容描述】{image_summary}"
        ).strip()
    elif media_url and not use_multimodal_image:
        final_user_msg = f"{final_user_msg}\n{image_attachment_note()}".strip()
    if media_url and use_multimodal_image:
        content_parts = []
        if final_user_msg.strip():
            content_parts.append({"type": "text", "text": final_user_msg.strip()})
        content_parts.append({"type": "image_url", "image_url": {"url": media_url}})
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


def build_persona_prompt(persona: Persona, roleplay: bool = False) -> str:
    """Build the system persona block from layer-structured persona data."""
    persona_data = sync_layer0(persona.persona_data or {})
    mode_rules = build_mode_rules(roleplay)
    if "layer0_hard_rules" not in persona_data:
        return (
            f"你是在模拟一个名叫「{persona.name}」的真实人通过微信聊天。\n"
            f"人格设定: {json.dumps(persona_data, ensure_ascii=False)}\n\n"
            "请严格按照以上人格设定进行对话，使用这个人的语气、风格、口头禅来回复。"
            "不要说「作为AI」之类的话。\n\n"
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
  姓名: {identity.get('name', persona.name)} | 年龄: {identity.get('age_range', '')} | 职业: {identity.get('occupation_or_role', '')} | 城市: {identity.get('city', '')}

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
