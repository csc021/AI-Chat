"""Text-to-speech gateway."""

from __future__ import annotations

import hashlib
from pathlib import Path

from openai import OpenAI

from app.config import TTS_API_KEY, TTS_BASE_URL, TTS_ENABLED, TTS_MODEL, TTS_PROVIDER
from app.tts.providers import resolve_voice_id


AUDIO_DIR = Path(__file__).resolve().parent.parent.parent / "static" / "chat-audio"
AUDIO_DIR.mkdir(parents=True, exist_ok=True)


class TTSGatewayError(Exception):
    pass


class TTSGateway:
    def __init__(self) -> None:
        self.enabled = TTS_ENABLED

    def synthesize(self, text: str, voice_id: str | None = None, response_format: str = "mp3") -> str | None:
        clean_text = (text or "").strip()
        if not self.enabled or not clean_text:
            return None
        if TTS_PROVIDER != "openai":
            raise TTSGatewayError(f"不支持的 TTS_PROVIDER: {TTS_PROVIDER}")
        if not TTS_API_KEY:
            raise TTSGatewayError("TTS_API_KEY 未配置")

        voice = resolve_voice_id(voice_id)
        ext = self._extension(response_format)
        digest = hashlib.sha256(
            f"{TTS_PROVIDER}|{TTS_MODEL}|{voice.provider_voice}|{response_format}|{clean_text}".encode("utf-8")
        ).hexdigest()[:32]
        filename = f"ai_voice_{digest}{ext}"
        path = AUDIO_DIR / filename
        if path.exists() and path.stat().st_size > 0:
            return f"/static/chat-audio/{filename}"

        client = OpenAI(api_key=TTS_API_KEY, base_url=TTS_BASE_URL)
        response = client.audio.speech.create(
            model=TTS_MODEL,
            voice=voice.provider_voice,
            input=clean_text,
            response_format=response_format,
        )
        self._write_response(response, path)
        if not path.exists() or path.stat().st_size <= 0:
            raise TTSGatewayError("TTS 生成失败")
        return f"/static/chat-audio/{filename}"

    @staticmethod
    def _extension(response_format: str) -> str:
        return {
            "mp3": ".mp3",
            "wav": ".wav",
            "opus": ".opus",
            "aac": ".aac",
            "flac": ".flac",
            "pcm": ".pcm",
        }.get(response_format, ".mp3")

    @staticmethod
    def _write_response(response: object, path: Path) -> None:
        if hasattr(response, "stream_to_file"):
            response.stream_to_file(str(path))
            return
        content = getattr(response, "content", None)
        if isinstance(content, bytes):
            path.write_bytes(content)
            return
        if isinstance(response, bytes):
            path.write_bytes(response)
            return
        raise TTSGatewayError("无法写入 TTS 响应")
