"""Sticker library matching for assistant replies."""

from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
import re
from typing import Any

from app.models.models import Persona


STICKER_PATTERN = re.compile(r"\[表情包[:：]\s*([^\]]+?)\s*\]")


@dataclass(frozen=True)
class Sticker:
    group: str
    url: str
    tags: tuple[str, ...]


@dataclass(frozen=True)
class StickerMatch:
    content: str
    media_url: str | None
    query: str | None

    @property
    def message_type(self) -> str:
        return "meme" if self.media_url else "text"


LOVER_STICKERS: tuple[Sticker, ...] = (
    Sticker("lovers", "/static/stickers/lovers/lover_01.jpg", ("可爱", "开心", "高兴", "笑", "喜欢")),
    Sticker("lovers", "/static/stickers/lovers/lover_02.jpg", ("可爱", "开心", "高兴", "笑")),
    Sticker("lovers", "/static/stickers/lovers/lover_03.jpg", ("可爱", "生气", "气", "哼")),
    Sticker("lovers", "/static/stickers/lovers/lover_04.jpg", ("好的", "好", "收到", "小猫")),
    Sticker("lovers", "/static/stickers/lovers/lover_05.jpg", ("害羞", "脸红", "羞", "不好意思")),
    Sticker("lovers", "/static/stickers/lovers/lover_06.jpg", ("害羞", "脸红", "羞", "不好意思")),
    Sticker("lovers", "/static/stickers/lovers/lover_07.jpg", ("感谢", "谢谢", "感动", "小猫")),
    Sticker("lovers", "/static/stickers/lovers/lover_08.jpg", ("撒娇", "疑惑", "困惑", "问号")),
    Sticker("lovers", "/static/stickers/lovers/lover_09.jpg", ("比心", "爱你", "喜欢", "心", "亲亲")),
    Sticker("lovers", "/static/stickers/lovers/lover_10.jpg", ("生气", "气", "哼", "小猫")),
    Sticker("lovers", "/static/stickers/lovers/lover_11.jpg", ("生气", "撒娇", "委屈", "哼")),
    Sticker("lovers", "/static/stickers/lovers/lover_12.jpg", ("生气", "撒娇", "委屈", "哼")),
)


FRIEND_STICKERS: tuple[Sticker, ...] = (
    Sticker("friends", "/static/stickers/friends/friend_01.jpg", ("愤怒", "生气", "怒", "气")),
    Sticker("friends", "/static/stickers/friends/friend_02.jpg", ("抽象", "疑惑", "困惑", "问号")),
    Sticker("friends", "/static/stickers/friends/friend_03.jpg", ("抽象", "表情包", "搞笑", "离谱")),
    Sticker("friends", "/static/stickers/friends/friend_04.jpg", ("无语", "沉默", "尴尬")),
    Sticker("friends", "/static/stickers/friends/friend_05.jpg", ("无语", "沉默", "尴尬")),
    Sticker("friends", "/static/stickers/friends/friend_06.jpg", ("无语", "沉默", "尴尬")),
    Sticker("friends", "/static/stickers/friends/friend_07.jpg", ("无语", "沉默", "尴尬")),
    Sticker("friends", "/static/stickers/friends/friend_08.jpg", ("生气", "气", "怒")),
    Sticker("friends", "/static/stickers/friends/friend_09.jpg", ("疑惑", "困惑", "问号", "小猫")),
    Sticker("friends", "/static/stickers/friends/friend_10.jpg", ("疑惑", "困惑", "问号")),
    Sticker("friends", "/static/stickers/friends/friend_11.jpg", ("疑惑", "困惑", "问号")),
    Sticker("friends", "/static/stickers/friends/friend_12.jpg", ("疑惑", "困惑", "问号")),
)


def resolve_sticker_reply(reply: str, persona: Persona) -> StickerMatch:
    match = STICKER_PATTERN.search(reply)
    if not match:
        return StickerMatch(content=reply.strip(), media_url=None, query=None)

    query = match.group(1).strip()
    content = STICKER_PATTERN.sub("", reply, count=1).strip()
    sticker = find_sticker(query, persona)
    return StickerMatch(content=content, media_url=sticker.url if sticker else None, query=query)


def find_sticker(query: str, persona: Persona) -> Sticker | None:
    group = infer_sticker_group(persona)
    primary = LOVER_STICKERS if group == "lovers" else FRIEND_STICKERS
    fallback = FRIEND_STICKERS if group == "lovers" else LOVER_STICKERS
    return _best_match(query, primary) or _best_match(query, fallback)


def infer_sticker_group(persona: Persona) -> str:
    text = f"{persona.name} {json.dumps(persona.persona_data or {}, ensure_ascii=False)}"
    lover_words = ("恋人", "情侣", "男友", "女友", "老婆", "老公", "暧昧", "伴侣")
    return "lovers" if any(word in text for word in lover_words) else "friends"


def _best_match(query: str, stickers: tuple[Sticker, ...]) -> Sticker | None:
    normalized = query.strip().lower()
    scored: list[tuple[int, Sticker]] = []
    for sticker in stickers:
        score = 0
        for tag in sticker.tags:
            tag_text = tag.lower()
            if tag_text == normalized:
                score += 4
            elif tag_text in normalized or normalized in tag_text:
                score += 2
        if sticker.group in normalized:
            score += 1
        if score:
            scored.append((score, sticker))
    if not scored:
        return _stable_pick(normalized, stickers)
    best_score = max(score for score, _ in scored)
    candidates = [sticker for score, sticker in scored if score == best_score]
    return _stable_pick(normalized, tuple(candidates))


def _stable_pick(seed: str, stickers: tuple[Sticker, ...]) -> Sticker | None:
    if not stickers:
        return None
    digest = hashlib.sha256(seed.encode("utf-8")).digest()
    return stickers[int.from_bytes(digest[:2], "big") % len(stickers)]
