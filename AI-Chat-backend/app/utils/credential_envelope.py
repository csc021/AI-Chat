"""Short-lived authenticated encryption for queued custom API credentials."""

from __future__ import annotations

import base64
import hashlib
import json
import os
import time
from typing import Any

from cryptography.hazmat.primitives.ciphers.aead import AESGCM


_AAD = b"ai-chat/custom-api-config/v1"
_EPHEMERAL_KEY_MATERIAL = base64.urlsafe_b64encode(os.urandom(48)).decode("ascii")


class CredentialEnvelopeError(ValueError):
    """Raised when a credential envelope is invalid, expired or unavailable."""


def encrypt_api_config(
    *,
    provider: str | None,
    api_key: str | None,
    endpoint: str | None,
    model: str | None,
) -> str | None:
    if provider != "custom":
        return None
    if not api_key or not endpoint or not model:
        raise CredentialEnvelopeError("自定义模型配置不完整")

    payload = json.dumps(
        {
            "provider": "custom",
            "api_key": api_key,
            "endpoint": endpoint,
            "model": model,
            "created_at": int(time.time()),
        },
        ensure_ascii=True,
        separators=(",", ":"),
    ).encode("utf-8")
    nonce = os.urandom(12)
    encrypted = AESGCM(_encryption_key()).encrypt(nonce, payload, _AAD)
    return "v1." + base64.urlsafe_b64encode(nonce + encrypted).decode("ascii")


def decrypt_api_config(envelope: str | None) -> dict[str, Any] | None:
    if not envelope:
        return None
    if not envelope.startswith("v1."):
        raise CredentialEnvelopeError("自定义模型凭据格式无效")
    try:
        raw = base64.urlsafe_b64decode(envelope[3:].encode("ascii"))
        nonce, ciphertext = raw[:12], raw[12:]
        payload = AESGCM(_encryption_key()).decrypt(nonce, ciphertext, _AAD)
        result = json.loads(payload.decode("utf-8"))
    except Exception as exc:
        raise CredentialEnvelopeError("自定义模型凭据无法解密") from exc

    if not isinstance(result, dict) or result.get("provider") != "custom":
        raise CredentialEnvelopeError("自定义模型凭据内容无效")
    created_at = int(result.get("created_at") or 0)
    ttl = int(os.getenv("LLM_CREDENTIAL_TTL_SECONDS", "86400"))
    if created_at <= 0 or int(time.time()) - created_at > ttl:
        raise CredentialEnvelopeError("自定义模型凭据已过期，请重新发送")
    return result


def _encryption_key() -> bytes:
    material = (
        os.getenv("CHAT_CREDENTIAL_ENCRYPTION_KEY")
        or os.getenv("SECRET_KEY")
        or _EPHEMERAL_KEY_MATERIAL
    )
    return hashlib.sha256(material.encode("utf-8")).digest()
