"""Aliyun ASR integration for user voice messages."""

from __future__ import annotations

import logging
import time
from typing import Any

import httpx

from app.config import ASR_API_KEY, ASR_MODEL, ASR_PROVIDER, ASR_PUBLIC_BASE_URL, ASR_TIMEOUT_SECONDS
from app.infra.chat_media import MediaAsset

logger = logging.getLogger("app.asr")


class ASRGatewayError(Exception):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


class ASRGateway:
    def __init__(self, provider: str | None = None) -> None:
        self.provider = (provider or ASR_PROVIDER or "dashscope").strip().lower()

    def transcribe(self, asset: MediaAsset) -> str:
        if asset.message_type != "voice":
            raise ASRGatewayError("AUDIO_TRANSCRIPTION_FAILED", "媒体类型不是语音")
        if self.provider != "dashscope":
            raise ASRGatewayError("AUDIO_TRANSCRIPTION_FAILED", f"不支持的 ASR_PROVIDER: {self.provider}")
        return self._transcribe_dashscope(asset)

    def _transcribe_dashscope(self, asset: MediaAsset) -> str:
        if not ASR_API_KEY:
            raise ASRGatewayError("AUDIO_TRANSCRIPTION_FAILED", "未配置 ASR_API_KEY")
        if not ASR_PUBLIC_BASE_URL:
            raise ASRGatewayError("AUDIO_TRANSCRIPTION_FAILED", "未配置 ASR_PUBLIC_BASE_URL")
        try:
            from dashscope.audio.asr import Transcription
            import dashscope
        except ImportError as exc:
            raise ASRGatewayError("AUDIO_TRANSCRIPTION_FAILED", "缺少 dashscope 依赖") from exc

        dashscope.api_key = ASR_API_KEY
        file_url = f"{ASR_PUBLIC_BASE_URL}{asset.relative_url}"
        started = time.perf_counter()
        try:
            response = _start_transcription(Transcription, file_url)
            immediate_text = _extract_transcript_text(response)
            if immediate_text:
                return immediate_text
            task_id = _get_nested(response, "output", "task_id")
            if not task_id:
                raise ASRGatewayError("AUDIO_TRANSCRIPTION_FAILED", "ASR 任务创建失败")
            deadline = time.time() + ASR_TIMEOUT_SECONDS
            result: Any = None
            while time.time() < deadline:
                result = _fetch_transcription(Transcription, task_id)
                status = str(_get_nested(result, "output", "task_status") or "").upper()
                if status in {"SUCCEEDED", "SUCCESS"}:
                    text = _extract_transcript_text(result)
                    if not text:
                        raise ASRGatewayError("AUDIO_TRANSCRIPTION_FAILED", "语音识别结果为空")
                    logger.info(
                        "asr_completed provider=dashscope model=%s url=%s latency_ms=%s result_chars=%s",
                        ASR_MODEL,
                        asset.relative_url,
                        int((time.perf_counter() - started) * 1000),
                        len(text),
                    )
                    return text
                if status in {"FAILED", "CANCELED", "UNKNOWN"}:
                    message = str(_get_nested(result, "output", "message") or "ASR 任务失败")
                    raise ASRGatewayError("AUDIO_TRANSCRIPTION_FAILED", message)
                time.sleep(1)
        except ASRGatewayError:
            raise
        except Exception as exc:
            raise ASRGatewayError("AUDIO_TRANSCRIPTION_FAILED", "语音识别失败") from exc
        raise ASRGatewayError("AUDIO_TRANSCRIPTION_FAILED", "语音识别超时")


def _start_transcription(transcription: Any, file_url: str) -> Any:
    kwargs = {"model": ASR_MODEL, "file_urls": [file_url]}
    if hasattr(transcription, "async_call"):
        return transcription.async_call(**kwargs)
    if hasattr(transcription, "call"):
        return transcription.call(**kwargs)
    raise ASRGatewayError("AUDIO_TRANSCRIPTION_FAILED", "dashscope ASR SDK 不支持文件转写")


def _fetch_transcription(transcription: Any, task_id: str) -> Any:
    if hasattr(transcription, "fetch"):
        return transcription.fetch(task=task_id)
    if hasattr(transcription, "wait"):
        return transcription.wait(task=task_id)
    if hasattr(transcription, "wait_for_complete"):
        return transcription.wait_for_complete(task=task_id)
    raise ASRGatewayError("AUDIO_TRANSCRIPTION_FAILED", "dashscope ASR SDK 不支持任务查询")


def _get_nested(value: Any, *path: str) -> Any:
    current = value
    for part in path:
        if isinstance(current, dict):
            current = current.get(part)
        else:
            current = getattr(current, part, None)
        if current is None:
            return None
    return current


def _extract_transcript_text(result: Any) -> str:
    transcripts = _get_nested(result, "output", "results") or _get_nested(result, "output", "transcripts") or []
    parts: list[str] = []
    if isinstance(transcripts, list):
        for item in transcripts:
            transcription_url = _get_nested(item, "transcription_url")
            if isinstance(transcription_url, str) and transcription_url.startswith(("http://", "https://")):
                remote_text = _extract_transcript_from_url(transcription_url)
                if remote_text:
                    parts.append(remote_text)
            text = (
                _get_nested(item, "transcription")
                or _get_nested(item, "text")
                or _get_nested(item, "sentence")
            )
            if isinstance(text, str) and text.strip():
                parts.append(text.strip())
    direct = _get_nested(result, "output", "text")
    if isinstance(direct, str) and direct.strip():
        parts.append(direct.strip())
    return "\n".join(parts).strip()


def _extract_transcript_from_url(url: str) -> str:
    try:
        response = httpx.get(url, timeout=30)
        response.raise_for_status()
        payload = response.json()
    except Exception:
        logger.exception("asr_transcription_url_fetch_failed")
        return ""
    return _extract_transcript_text(payload) or _extract_text_recursive(payload)


def _extract_text_recursive(value: Any) -> str:
    parts: list[str] = []
    if isinstance(value, dict):
        for key, item in value.items():
            if key in {"text", "transcription", "sentence"} and isinstance(item, str) and item.strip():
                parts.append(item.strip())
            else:
                nested = _extract_text_recursive(item)
                if nested:
                    parts.append(nested)
    elif isinstance(value, list):
        for item in value:
            nested = _extract_text_recursive(item)
            if nested:
                parts.append(nested)
    return "\n".join(parts).strip()
