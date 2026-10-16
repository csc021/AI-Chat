"""Parse model output into one deterministic assistant action."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from enum import Enum
import json
import re
from typing import Any


class AssistantActionKind(str, Enum):
    TEXT = "text"
    VOICE = "voice"
    STICKER = "sticker"
    IMAGE = "image"
    TRANSFER = "transfer"


class AssistantActionError(ValueError):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


@dataclass(frozen=True, slots=True)
class AssistantAction:
    kind: AssistantActionKind
    text: str = ""
    voice_id: str | None = None
    sticker_keyword: str | None = None
    image_prompt: str | None = None
    amount: str | None = None
    note: str = ""
    accept_transfer: bool = False

    @property
    def message_type(self) -> str:
        return "meme" if self.kind is AssistantActionKind.STICKER else self.kind.value


@dataclass(frozen=True, slots=True)
class _Candidate:
    position: int
    action: AssistantAction


_VOICE_PATTERN = re.compile(r"\[\[VOICE\s+(?P<body>[^\]\r\n]{1,500})\]\]", re.IGNORECASE)
_IMAGE_PATTERN = re.compile(r"\[\[IMAGE\s+prompt=(?P<prompt>[^\]\r\n]{1,1000})\]\]", re.IGNORECASE)
_TRANSFER_PATTERN = re.compile(
    r"\[\[TRANSFER\s+amount=(?P<amount>\d{1,8}(?:\.\d{1,2})?)(?:\s+note=(?P<note>[^\]\r\n]{0,80}))?\]\]",
    re.IGNORECASE,
)
_STICKER_PATTERN = re.compile(r"\[表情包[：:]\s*(?P<keyword>[^\]\r\n]{1,40})\]", re.IGNORECASE)
_TRANSFER_ACCEPT_PATTERN = re.compile(r"\[\[TRANSFER_ACCEPT\]\]", re.IGNORECASE)
_ACTION_MARKER_START = re.compile(r"\[\[(?:VOICE|IMAGE|TRANSFER)\b", re.IGNORECASE)
_VOICE_ID_PATTERN = re.compile(r"^[A-Za-z0-9_.-]{1,40}$")

_REQUEST_PATTERNS: tuple[tuple[AssistantActionKind, re.Pattern[str]], ...] = (
    (
        AssistantActionKind.VOICE,
        re.compile(r"(?:用语音(?:回复|回(?:复)?我|说)|发(?:一条)?语音(?:回复|给我|过来)|语音回复)"),
    ),
    (
        AssistantActionKind.STICKER,
        re.compile(r"(?:发(?:一个|张)?表情包|用表情包(?:回复|回(?:复)?我))"),
    ),
    (
        AssistantActionKind.IMAGE,
        re.compile(r"(?:生成|画|绘制|创作)(?:一张|一个|幅)?[^，。！？\n]{0,30}(?:图|图片|画)"),
    ),
)
_NEGATED_REQUEST = re.compile(r"(?:不要|不用|无需|别)[^，。！？\n]{0,8}(?:语音|表情包|生成|画|绘制|创作)")


def detect_requested_action(user_text: str) -> str | None:
    """Conservatively detect an explicit request for one assistant media action."""
    text = (user_text or "").strip()
    if not text or _NEGATED_REQUEST.search(text):
        return None
    for kind, pattern in _REQUEST_PATTERNS:
        if pattern.search(text):
            return kind.value
    return None


def parse_assistant_action(reply: str) -> AssistantAction:
    """Return one action or reject ambiguous/malformed structured output."""
    text = (reply or "").strip()
    accept_transfer = bool(_TRANSFER_ACCEPT_PATTERN.search(text))
    visible_text = _TRANSFER_ACCEPT_PATTERN.sub("", text).strip()

    json_action = _parse_json_action(visible_text, accept_transfer)
    if json_action is not None:
        return json_action

    candidates: list[_Candidate] = []
    valid_spans: list[tuple[int, int]] = []
    for match in _VOICE_PATTERN.finditer(visible_text):
        candidates.append(_Candidate(match.start(), _voice_action(match.group("body"), accept_transfer)))
        valid_spans.append(match.span())
    for match in _IMAGE_PATTERN.finditer(visible_text):
        prompt = match.group("prompt").strip()
        if not prompt:
            raise AssistantActionError("ASSISTANT_ACTION_INVALID", "图片动作缺少描述")
        candidates.append(
            _Candidate(
                match.start(),
                AssistantAction(
                    kind=AssistantActionKind.IMAGE,
                    image_prompt=prompt,
                    accept_transfer=accept_transfer,
                ),
            )
        )
        valid_spans.append(match.span())
    for match in _TRANSFER_PATTERN.finditer(visible_text):
        candidates.append(
            _Candidate(
                match.start(),
                AssistantAction(
                    kind=AssistantActionKind.TRANSFER,
                    amount=_normalize_amount(match.group("amount")),
                    note=(match.group("note") or "").strip(),
                    accept_transfer=accept_transfer,
                ),
            )
        )
        valid_spans.append(match.span())
    for match in _STICKER_PATTERN.finditer(visible_text):
        candidates.append(
            _Candidate(
                match.start(),
                AssistantAction(
                    kind=AssistantActionKind.STICKER,
                    sticker_keyword=match.group("keyword").strip(),
                    accept_transfer=accept_transfer,
                ),
            )
        )

    marker_text = visible_text
    for start, end in reversed(valid_spans):
        marker_text = marker_text[:start] + marker_text[end:]
    if _ACTION_MARKER_START.search(marker_text):
        raise AssistantActionError("ASSISTANT_ACTION_INVALID", "媒体动作格式无效")
    if len(candidates) > 1:
        raise AssistantActionError("ASSISTANT_ACTION_CONFLICT", "一次回复只能包含一个主动作")
    if candidates:
        return candidates[0].action
    return AssistantAction(
        kind=AssistantActionKind.TEXT,
        text=visible_text,
        accept_transfer=accept_transfer,
    )


def _voice_action(body: str, accept_transfer: bool) -> AssistantAction:
    voice_match = re.search(r"(?:^|\s)voice=(?P<voice>[A-Za-z0-9_.-]{1,40})\s*$", body)
    voice_id = voice_match.group("voice") if voice_match else None
    text_part = body[: voice_match.start()].strip() if voice_match else body.strip()
    if not text_part.lower().startswith("text="):
        raise AssistantActionError("ASSISTANT_ACTION_INVALID", "语音动作缺少 text 属性")
    text = text_part[5:].strip()
    if not text or len(text) > 240:
        raise AssistantActionError("ASSISTANT_ACTION_INVALID", "语音内容为空或过长")
    return AssistantAction(
        kind=AssistantActionKind.VOICE,
        text=text,
        voice_id=voice_id,
        accept_transfer=accept_transfer,
    )


def _parse_json_action(text: str, accept_transfer: bool) -> AssistantAction | None:
    candidate = text.strip()
    if candidate.startswith("```json") and candidate.endswith("```"):
        candidate = candidate[7:-3].strip()
    elif candidate.startswith("```") and candidate.endswith("```"):
        candidate = candidate[3:-3].strip()
    if not candidate.startswith("{") or not candidate.endswith("}"):
        return None
    try:
        payload = json.loads(candidate)
    except json.JSONDecodeError:
        return None
    if not isinstance(payload, dict):
        return None
    action_type = str(payload.get("type") or payload.get("message_type") or "").strip().lower()
    if action_type in {"voice", "ai_voice"}:
        content = str(payload.get("text") or payload.get("content") or "").strip()
        voice_id = str(payload.get("voice") or payload.get("voice_id") or "").strip() or None
        if not content or len(content) > 240 or (voice_id and not _VOICE_ID_PATTERN.fullmatch(voice_id)):
            raise AssistantActionError("ASSISTANT_ACTION_INVALID", "语音动作字段无效")
        return AssistantAction(
            kind=AssistantActionKind.VOICE,
            text=content,
            voice_id=voice_id,
            accept_transfer=accept_transfer,
        )
    if action_type in {"image", "ai_image"}:
        prompt = str(payload.get("prompt") or payload.get("description") or "").strip()
        if not prompt or len(prompt) > 1000:
            raise AssistantActionError("ASSISTANT_ACTION_INVALID", "图片动作字段无效")
        return AssistantAction(
            kind=AssistantActionKind.IMAGE,
            image_prompt=prompt,
            accept_transfer=accept_transfer,
        )
    if action_type in {"sticker", "meme"}:
        keyword = str(payload.get("keyword") or payload.get("content") or "").strip()
        if not keyword or len(keyword) > 40:
            raise AssistantActionError("ASSISTANT_ACTION_INVALID", "表情动作字段无效")
        return AssistantAction(
            kind=AssistantActionKind.STICKER,
            sticker_keyword=keyword,
            accept_transfer=accept_transfer,
        )
    if action_type in {"transfer", "ai_transfer"}:
        nested: dict[str, Any] = payload.get("transfer") if isinstance(payload.get("transfer"), dict) else payload
        return AssistantAction(
            kind=AssistantActionKind.TRANSFER,
            amount=_normalize_amount(nested.get("amount")),
            note=str(nested.get("note") or "").strip()[:80],
            accept_transfer=accept_transfer,
        )
    return None


def _normalize_amount(value: Any) -> str:
    try:
        amount = Decimal(str(value)).quantize(Decimal("0.01"))
    except (InvalidOperation, TypeError, ValueError) as exc:
        raise AssistantActionError("ASSISTANT_ACTION_INVALID", "转账金额无效") from exc
    if amount <= 0 or amount > Decimal("99999999.99"):
        raise AssistantActionError("ASSISTANT_ACTION_INVALID", "转账金额无效")
    return f"{amount:.2f}"
