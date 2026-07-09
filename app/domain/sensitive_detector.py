"""敏感信息检测与脱敏服务

自动识别并脱敏聊天记录中的：
- 身份证号 (18位/15位)
- 银行卡号 (16-19位)
- 手机号 (11位)
- 邮箱地址
- 健康/医疗关键词（简单规则匹配）
"""

import re
from typing import Tuple


# ============ 正则规则 ============

# 中国大陆身份证号（18位 + 15位旧版）
ID_CARD_PATTERN = re.compile(
    r'\b[1-9]\d{5}(?:19|20)\d{2}(?:0[1-9]|1[0-2])(?:0[1-9]|[12]\d|3[01])\d{3}[\dXx]\b'  # 18位
    r'|'
    r'\b[1-9]\d{5}\d{2}(?:0[1-9]|1[0-2])(?:0[1-9]|[12]\d|3[01])\d{3}\b'  # 15位
)

# 银行卡号（16-19位连续数字，带常见前缀 62/4/5 开头）
BANK_CARD_PATTERN = re.compile(
    r'\b(?:62|4[0-9]|5[1-5])\d{2}[\s-]?\d{4}[\s-]?\d{4}[\s-]?\d{4}[\s-]?\d{0,3}\b'
)

# 手机号（中国大陆 11 位 1 开头）
PHONE_PATTERN = re.compile(
    r'\b1[3-9]\d{9}\b'
)

# 邮箱
EMAIL_PATTERN = re.compile(
    r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b'
)

# 家庭住址关键词（启发式）
ADDRESS_KEYWORDS = [
    r'(?:省|市|区|县|镇|乡|村|路|街|巷|号|栋|单元|室|楼|层)\s*\d{1,5}',
    r'\d{1,5}\s*(?:号|栋|单元|室|楼|层)',
]

# 健康/医疗敏感关键词
HEALTH_KEYWORDS = [
    '病历', '诊断', '处方', '住院', '手术', '体检报告',
    '艾滋病', '乙肝', '结核', '精神病', '抑郁症', '焦虑症',
    '血糖', '血压', '肿瘤', '癌症', '化疗', '放疗',
    '医保', '社保卡号', '健康档案',
]

# 其他敏感信息模式
SENSITIVE_PATTERNS = [
    (re.compile(p, re.IGNORECASE), "[地址信息已脱敏]") for p in ADDRESS_KEYWORDS
]


def detect_and_redact(text: str) -> Tuple[str, dict]:
    """检测并脱敏文本中的敏感信息。

    Returns:
        (redacted_text, detection_report)
        detection_report: {
            "has_sensitive": bool,
            "categories": {"id_card": int, "bank_card": int, "phone": int, "email": int, "health": int, "address": int},
            "redacted": bool
        }
    """
    report = {
        "has_sensitive": False,
        "categories": {},
        "redacted": False,
    }
    result = text

    # 1. 身份证号
    id_matches = ID_CARD_PATTERN.findall(result)
    if id_matches:
        report["categories"]["id_card"] = len(id_matches)
        result = ID_CARD_PATTERN.sub("[身份证号已脱敏]", result)
        report["redacted"] = True

    # 2. 银行卡号
    bank_matches = BANK_CARD_PATTERN.findall(result)
    if bank_matches:
        report["categories"]["bank_card"] = len(bank_matches)
        result = BANK_CARD_PATTERN.sub("[银行卡号已脱敏]", result)
        report["redacted"] = True

    # 3. 手机号
    phone_matches = PHONE_PATTERN.findall(result)
    if phone_matches:
        report["categories"]["phone"] = len(phone_matches)
        result = PHONE_PATTERN.sub("[手机号已脱敏]", result)
        report["redacted"] = True

    # 4. 邮箱
    email_matches = EMAIL_PATTERN.findall(result)
    if email_matches:
        report["categories"]["email"] = len(email_matches)
        result = EMAIL_PATTERN.sub("[邮箱已脱敏]", result)
        report["redacted"] = True

    # 5. 健康/医疗关键词
    health_count = 0
    for kw in HEALTH_KEYWORDS:
        count = len(re.findall(kw, result, re.IGNORECASE))
        if count > 0:
            health_count += count
    if health_count > 0:
        report["categories"]["health"] = health_count
        # 标注但不完全替换关键词（保留对话语义）
        report["redacted"] = True

    # 6. 地址信息
    addr_count = 0
    for pattern, replacement in SENSITIVE_PATTERNS:
        matches = pattern.findall(result)
        if matches:
            addr_count += len(matches)
            result = pattern.sub(replacement, result)
    if addr_count > 0:
        report["categories"]["address"] = addr_count
        report["redacted"] = True

    report["has_sensitive"] = len(report["categories"]) > 0

    return result, report


def has_blocked_content(text: str) -> bool:
    """检查是否包含必须拦截的内容（如完整身份证号+姓名组合等高风险场景）"""
    # 简单规则：同时出现身份证号和"姓名"/"名字"关键词时标记为高风险
    has_id = bool(ID_CARD_PATTERN.search(text))
    has_name_kw = bool(re.search(r'(?:姓名|名字|真实姓名|身份证)', text))
    return has_id and has_name_kw
