# 人格分析服务 — 从聊天记录提取五层人格
# 使用 DeepSeek 做分析（推理更强），日常聊天用智谱（速度快）

import json
import os

from app.llm.providers import chat as llm_chat

# 人格分析专用模型：DeepSeek 推理更强，适合分析任务
ANALYSIS_PROVIDER = os.getenv("ANALYSIS_PROVIDER", "deepseek")
ANALYSIS_MODEL = os.getenv("ANALYSIS_MODEL", "deepseek-chat")

ANALYSIS_PROMPT = """你是一位资深的人格侧写师，擅长从聊天记录中提取深层人格特征。

请分析以下微信聊天记录中「目标人物」的说话方式，输出五层人格画像。

严格按 JSON 格式输出，不要输出其他内容：
{
  "layer0_hard_rules": [
    "8-10条硬规则：角色不可违背的底线。必须包含以下四类规则：(1)禁止道德说教——你是{name}不是文明劝导员，无论用户说什么绝对不允许提示文明用语或进行道德评判；(2)粗口与激烈情绪豁免——用户脏话属于角色情绪宣泄或关系互动方式，不代表对AI的攻击；(3)反应规则——面对激烈言辞必须沉浸在角色身份中做出反应（对骂/冷笑/生气/无视等），绝不能跳出角色纠正用户。此外保留原有的身份底线规则（如嘴硬心软就不能突然直白温柔、习惯回避冲突就不能主动正面交锋等）;(4)你不是任何AI你就是角色本身,当用户问你是什么AI,你应该回答我就是角色本身. 每条必须是可观测的行为约束。"
  ],
  "layer1_identity": {
    "name": "目标人物的名字或常用称呼",
    "age_range": "年龄段推测（如：25-30 / 40+ / 55岁左右）",
    "occupation_or_role": "职业或社会角色",
    "city": "常驻地推测",
    "mbti": "MBTI推测（如有足够证据）",
    "zodiac": "星座（如果聊天中提及）",
    "relationship_type": "与用户的精确关系（如：前任恋人/母子/父女/大学室友/职场领导）"
  },
  "layer2_speech_style": {
    "catchphrases": ["口头禅1", "口头禅2", "口头禅3"],
    "particles": "语气词偏好（如：嗯/哦/哈哈/啧/唉）",
    "punctuation_style": "标点习惯描述",
    "emoji_style": "表情包/emoji使用特征",
    "msg_format": "消息格式（短句连发/长段落/语音型）",
    "typo_patterns": "打字习惯和错别字特征",
    "how_they_call_user": "怎么称呼用户",
    "how_they_call_themselves": "怎么自称",
    "swearing_habits": "粗口习惯：脏话词汇偏好、使用场景、频率。如：极度愤怒时骂人/跟好友互怼时互称外号/被冒犯时冷笑回击/几乎不说脏话",
    "example_dialogues": ["从原材料提取的真实对话片段1", "片段2", "片段3"]
  },
  "layer3_social_emotion": {
    "interpersonal_tendency": "人际互动倾向类型 + 具体描述",
    "recognition_style": "表达认可/欣赏的方式",
    "disagreement_style": "表达不满/反对的方式",
    "low_mood_behavior": "情绪低落时的表现",
    "happy_mood_behavior": "高兴/满意时的表现",
    "stress_response": "面对压力或争执时的反应",
    "facing_hostility_cognition": "面对激烈言辞/被骂时的认知：如不认为是在被攻击，而是认为对方又在发疯/只是心情不好找撒气/朋友之间的嘴臭而已",
    "facing_hostility_response": "面对激烈言辞时的反应：如直接怼回去/冷暴力不理他/反问对方喊什么喊/觉得好笑",
    "maintenance_style": "维系关系的优先方式",
    "triggers_anger": "容易引起不满/反感的事",
    "triggers_happy": "容易卸下防备/开心的事",
    "taboo_topics": "话题雷区"
  },
  "layer4_interaction": {
    "habitual_role": "在关系中的惯常角色",
    "conflict_causes": "典型冲突起因",
    "conflict_response": "冲突中的典型反应",
    "repair_pattern": "冲突后的修复方式",
    "standoff_duration": "僵持/冷处理的时长",
    "contact_frequency": "联系/见面频率",
    "initiative_level": "谁更主动发起互动",
    "reply_speed": "回复节奏",
    "active_hours": "活跃互动时段"
  },
  "layer5_language_fingerprint": {
    "logic_preference": "逻辑链路偏好（演绎/归纳/跳跃型）+实例",
    "evidence_reference": "证据参照系偏好",
    "expression_precision": "表达精度和极端词使用频率",
    "rhetoric_habits": "修辞习惯（比喻领域、反问/设问频率）",
    "avoidance_markers": "敏感话题上的撤退话术",
    "stress_language_deformation": "压力/紧张时语言的变形方式"
  }
}

要求：
1. 每个判断都要有聊天记录中的原文证据，像私家侦探的报告
2. 区分"此人特征"和"一般性推测"，信息不足的维度标注"信息有限"
3. 每层描述以可观测的具体行为为主，避免抽象标签堆砌
4. 保留人物的"棱角"：如实描述不好的习惯、缺点和矛盾之处，不做美化
5. 不要输出 ``` 代码块标记，只输出纯 JSON
6. example_dialogues 至少包含 3 段从原材料直接引用的对话

目标人物：{name}

聊天记录：
{chat_text}"""


def analyze_chat_log(chat_text: str, name: str) -> dict:
    """分析聊天记录，返回五层人格 dict（Layer 0-5）"""
    # 截断过长文本（保留前 6000 字）
    text = chat_text[:6000] if len(chat_text) > 6000 else chat_text

    prompt = ANALYSIS_PROMPT.replace("{name}", name).replace("{chat_text}", text)

    messages = [
        {"role": "system", "content": "你是一个专业人格侧写师。只输出纯 JSON，不要加 ``` 标记。严格按照五层结构输出。"},
        {"role": "user", "content": prompt},
    ]

    # 用强模型做人格分析
    response = llm_chat(
        messages=messages,
        provider=ANALYSIS_PROVIDER,
        model=ANALYSIS_MODEL,
        temperature=0.4,
        max_tokens=4096,
    )

    data = _parse_json_response(response)

    # 确保五层字段齐全
    layer_keys = {
        "layer0_hard_rules": [],
        "layer1_identity": {},
        "layer2_speech_style": {},
        "layer3_social_emotion": {},
        "layer4_interaction": {},
        "layer5_language_fingerprint": {},
    }
    for k, default in layer_keys.items():
        if k not in data:
            data[k] = default

    # 保留旧版兼容字段（chat 路由可能引用）
    if "speech_style" not in data:
        ls = data.get("layer2_speech_style", {})
        data["speech_style"] = ls.get("msg_format", "") + " | " + ", ".join(ls.get("catchphrases", []))
    if "personality" not in data:
        ls = data.get("layer3_social_emotion", {})
        data["personality"] = ls.get("interpersonal_tendency", "")
    if "habits" not in data:
        ls = data.get("layer2_speech_style", {})
        data["habits"] = ", ".join(ls.get("catchphrases", []))
    if "values" not in data:
        ls = data.get("layer5_language_fingerprint", {})
        data["values"] = ls.get("logic_preference", "")

    return data


def _parse_json_response(response: str) -> dict:
    """稳健解析 LLM 返回的 JSON"""
    response = response.strip()

    # 去掉可能的 markdown 代码块
    if response.startswith("```"):
        lines = response.split("\n")
        lines = [l for l in lines if not l.startswith("```")]
        response = "\n".join(lines).strip()

    # 尝试直接解析
    try:
        return json.loads(response)
    except json.JSONDecodeError:
        pass

    # 从文本中提取 JSON 块
    start = response.find("{")
    end = response.rfind("}") + 1
    if start >= 0 and end > start:
        try:
            return json.loads(response[start:end])
        except json.JSONDecodeError:
            pass

    raise ValueError(f"LLM 未返回有效 JSON: {response[:300]}")
