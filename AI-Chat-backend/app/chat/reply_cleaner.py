"""Reply cleanup rules for chat mode."""

from __future__ import annotations

import re

from app.chat.types import PreparedChat
from app.domain.content_filter import strip_invisible_text


def clean_chat_mode_reply(reply: str, prepared: PreparedChat) -> str:
    reply = strip_invisible_text(reply)
    if prepared.roleplay_mode:
        return reply
    cleaned = reply
    cleaned = re.sub(r"（[^）]*(?:皱眉|沉默|叹气|看|笑|点头|摇头|走|坐|站|低头|抬头|语气|冷淡|温柔|轻轻|慢慢)[^）]*）", "", cleaned)
    cleaned = re.sub(r"\([^)]*(?:皱眉|沉默|叹气|看|笑|点头|摇头|走|坐|站|低头|抬头|语气|冷淡|温柔|轻轻|慢慢)[^)]*\)", "", cleaned)
    cleaned = re.sub(r"【[^】]*(?:皱眉|沉默|叹气|看|笑|点头|摇头|走|坐|站|低头|抬头|语气|冷淡|温柔|轻轻|慢慢)[^】]*】", "", cleaned)
    cleaned = re.sub(r"\*[^*]*(?:皱眉|沉默|叹气|看|笑|点头|摇头|走|坐|站|低头|抬头|语气|冷淡|温柔|轻轻|慢慢)[^*]*\*", "", cleaned)
    return cleaned.strip()

