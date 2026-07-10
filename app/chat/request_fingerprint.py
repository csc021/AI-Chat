"""Stable keyed fingerprints for chat request idempotency checks."""

from __future__ import annotations

import hashlib
import hmac
import json
import os
from urllib.parse import urlsplit, urlunsplit

from app.chat.types import ChatInput


_EPHEMERAL_FINGERPRINT_KEY = os.urandom(32)


def build_request_fingerprint(data: ChatInput, normalized_content: str) -> str:
    provider = _normalized_provider(data.provider)
    custom = provider == "custom"
    canonical = {
        "persona_id": int(data.persona_id),
        "session_id": int(data.session_id or 0),
        "content": normalized_content,
        "message_type": (data.message_type or "text").strip().lower(),
        "media_url": (data.media_url or "").strip(),
        "provider": provider,
        "model": _normalized_model(data.model),
        "custom_endpoint": _normalized_endpoint(data.api_endpoint) if custom else "",
        "custom_api_key": (data.api_key or "").strip() if custom else "",
    }
    serialized = json.dumps(
        canonical,
        ensure_ascii=True,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    return hmac.new(_fingerprint_key(), serialized, hashlib.sha256).hexdigest()


def fingerprints_match(left: str | None, right: str | None) -> bool:
    return bool(left and right and hmac.compare_digest(left, right))


def normalized_config_values(
    provider: str | None,
    model: str | None,
    endpoint: str | None,
    api_key: str | None,
) -> tuple[str, str, str, str]:
    return (
        _normalized_provider(provider),
        _normalized_model(model),
        _normalized_endpoint(endpoint),
        (api_key or "").strip(),
    )


def _fingerprint_key() -> bytes:
    value = (
        os.getenv("CHAT_REQUEST_FINGERPRINT_KEY")
        or os.getenv("CHAT_CREDENTIAL_ENCRYPTION_KEY")
        or os.getenv("SECRET_KEY")
    )
    return value.encode("utf-8") if value else _EPHEMERAL_FINGERPRINT_KEY


def _normalized_provider(value: str | None) -> str:
    return (value or "").strip().lower()


def _normalized_model(value: str | None) -> str:
    return (value or "").strip()


def _normalized_endpoint(value: str | None) -> str:
    raw = (value or "").strip()
    if not raw:
        return ""
    parsed = urlsplit(raw)
    return urlunsplit((
        parsed.scheme.lower(),
        parsed.netloc.lower(),
        parsed.path.rstrip("/"),
        parsed.query,
        parsed.fragment,
    ))
