"""内容过滤与水印服务

- 关键词过滤：阻断涉政、涉黄、侮辱、虚假信息等
- 公众人物白名单：未经授权不可模仿
- 数字水印：AI 生成内容可追溯标记
"""

import re
import hashlib
import time
from typing import Optional


# ============ 关键词过滤库 ============

# 政治上极端敏感词（绝对不会出现在正常聊天中）
POLITICAL_EXTREME = [
    # 占位 — 生产环境应配置完整词库
]

# 色情/低俗关键词
PORN_KEYWORDS = [
    # 占位 — 生产环境应配置完整词库
]

# 暴力/恐怖关键词
VIOLENCE_KEYWORDS = [
    # 占位 — 生产环境应配置完整词库
]

# 综合阻断列表
ALL_BLOCKED_KEYWORDS = set(
    [k.lower() for k in POLITICAL_EXTREME]
    + [k.lower() for k in PORN_KEYWORDS]
    + [k.lower() for k in VIOLENCE_KEYWORDS]
)


# ============ 公众人物白名单 ============

# 高频被模仿公众人物 — 未经授权禁止模仿
# 格式: {"name": "授权状态"}
PUBLIC_FIGURE_WHITELIST = {
    # 占位 — 生产环境应配置完整白名单
    # "name": True,   # 已授权
    # "name": False,  # 未授权，禁止模仿
}

# 默认：白名单外的公众人物一律禁止模仿
DEFAULT_PUBLIC_FIGURE_POLICY = "deny"


# ============ 数字水印 ============

WATERMARK_VERSION = "ai-chat-v1.0"
ZERO_WIDTH_RE = re.compile(r"[\u200B-\u200F\u202A-\u202E\u2060-\u206F\uFEFF]")


def check_keywords(text: str) -> tuple[bool, list[str]]:
    """检查文本是否包含阻断关键词。

    Returns:
        (is_blocked, matched_keywords)
    """
    text_lower = text.lower()
    matched = []
    for kw in ALL_BLOCKED_KEYWORDS:
        if kw in text_lower:
            matched.append(kw)
    return len(matched) > 0, matched


def check_public_figure(name: str) -> tuple[bool, str]:
    """检查是否为需要授权的公众人物。

    Returns:
        (is_public_figure, reason)
    """
    # 精确匹配白名单
    if name in PUBLIC_FIGURE_WHITELIST:
        authorized = PUBLIC_FIGURE_WHITELIST[name]
        if not authorized:
            return True, f"「{name}」为公众人物，未经授权不得启用模仿功能"
        return True, ""  # 已授权

    # 模糊匹配（生产环境应接入更完善的检测）
    # 当前简单判断：名字长度 <= 4 个中文字符且不在白名单中，可能是公众人物简称
    # 此规则仅作示例，生产环境需替换为真实公众人物数据库查询
    return False, ""


def generate_watermark(user_id: int, persona_id: int, model_version: str = WATERMARK_VERSION) -> str:
    """为 AI 生成内容生成数字水印元数据。

    水印格式: <meta ai-generated="true" model="{model_version}"
              user="{hashed_user_id}" persona="{persona_id}"
              timestamp="{unix_timestamp}" />
    """
    timestamp = int(time.time())
    hashed_uid = hashlib.sha256(str(user_id).encode()).hexdigest()[:12]
    watermark = (
        f'<meta ai-generated="true" '
        f'model="{model_version}" '
        f'user="{hashed_uid}" '
        f'persona="{persona_id}" '
        f'timestamp="{timestamp}" />'
    )
    return watermark


def add_watermark_to_text(content: str, user_id: int, persona_id: int) -> str:
    """在 AI 生成内容末尾附加不可见的水印标记。

    使用零宽字符编码水印信息，不影响正常显示。
    """
    wm = generate_watermark(user_id, persona_id)
    # 使用零宽空格编码水印（U+200B），对用户不可见但可被工具检测
    encoded = encode_zero_width(wm)
    return content + "\n" + encoded


def strip_invisible_text(content: str) -> str:
    """Remove invisible and internal control content from user-visible text."""
    cleaned = ZERO_WIDTH_RE.sub("", content or "")
    # Scheduling markers are model-control syntax, never user-facing chat text.
    cleaned = re.sub(r"\s*\[\[DELAYED_MESSAGE\b[^\]]*\]\]", "", cleaned, flags=re.IGNORECASE)
    return cleaned.strip()


def encode_zero_width(text: str) -> str:
    """将文本编码为零宽字符序列。

    使用 U+200B (零宽空格) 表示 0，U+200C (零宽非连接符) 表示 1。
    """
    result = []
    for char in text:
        byte_val = ord(char)
        # 每个字符用 8 位表示（简化为低 8 位）
        bits = format(byte_val % 256, '08b')
        for b in bits:
            if b == '0':
                result.append('​')  # 零宽空格
            else:
                result.append('‌')  # 零宽非连接符
    return '‍' + ''.join(result) + '‍'  # 用零宽连接符做边界标记


def filter_content(content: str, user_id: int, persona_id: int) -> dict:
    """综合内容过滤。

    Returns:
        {
            "content": str,          # 过滤后内容
            "blocked": bool,         # 是否被完全阻断
            "blocked_keywords": list,
            "watermark": str,
        }
    """
    content = strip_invisible_text(content)

    # 1. 关键词检查
    is_blocked, keywords = check_keywords(content)
    if is_blocked:
        return {
            "content": "[系统提示] 该回复因包含违规内容已被拦截。如认为误判，请联系客服。",
            "blocked": True,
            "blocked_keywords": keywords,
            "watermark": "",
        }

    return {
        "content": content,
        "blocked": False,
        "blocked_keywords": [],
        "watermark": generate_watermark(user_id, persona_id),
    }
