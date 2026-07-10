"""Text-to-speech gateway."""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import subprocess
import uuid

from openai import OpenAI

from app.config import (
    MEDIA_FFPROBE_BINARY,
    MEDIA_FFPROBE_TIMEOUT_SECONDS,
    TTS_API_KEY,
    TTS_BASE_URL,
    TTS_ENABLED,
    TTS_MAX_TEXT_CHARS,
    TTS_MODEL,
    TTS_PROVIDER,
    TTS_TIMEOUT_SECONDS,
)
from app.tts.providers import resolve_voice_id


AUDIO_DIR = Path(__file__).resolve().parent.parent.parent / "static" / "chat-audio"


class TTSGatewayError(Exception):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


class TTSGateway:
    def __init__(self, client: OpenAI | None = None) -> None:
        self.enabled = TTS_ENABLED
        self._client = client

    @property
    def available(self) -> bool:
        return bool(self.enabled and TTS_API_KEY and TTS_MODEL)

    def synthesize(self, text: str, voice_id: str | None = None, response_format: str = "mp3") -> str:
        clean_text = (text or "").strip()
        if not self.available:
            raise TTSGatewayError("AI_VOICE_UNAVAILABLE", "当前未配置语音合成服务")
        if not clean_text or len(clean_text) > TTS_MAX_TEXT_CHARS:
            raise TTSGatewayError("TTS_FAILED", "语音内容为空或过长")
        provider = (TTS_PROVIDER or "").strip().lower()
        if provider not in {"openai", "openai-compatible", "ggapi"}:
            raise TTSGatewayError("AI_VOICE_UNAVAILABLE", "当前 TTS 提供商不受支持")
        extension = self._extension(response_format)
        if extension is None:
            raise TTSGatewayError("TTS_FAILED", "不支持的语音输出格式")

        voice = resolve_voice_id(voice_id)
        digest = hashlib.sha256(
            f"{provider}|{TTS_MODEL}|{voice.provider_voice}|{response_format}|{clean_text}".encode("utf-8")
        ).hexdigest()[:32]
        filename = f"ai_voice_{digest}{extension}"
        AUDIO_DIR.mkdir(parents=True, exist_ok=True)
        path = AUDIO_DIR / filename
        if path.exists() and self._valid_audio(path, response_format):
            return f"/static/chat-audio/{filename}"

        client = self._client or OpenAI(
            api_key=TTS_API_KEY,
            base_url=TTS_BASE_URL,
            timeout=TTS_TIMEOUT_SECONDS,
        )
        temp_path = AUDIO_DIR / f".{filename}.{uuid.uuid4().hex}.part"
        try:
            response = client.audio.speech.create(
                model=TTS_MODEL,
                voice=voice.provider_voice,
                input=clean_text,
                response_format=response_format,
                timeout=TTS_TIMEOUT_SECONDS,
            )
            self._write_response(response, temp_path)
            if not self._valid_audio(temp_path, response_format):
                raise TTSGatewayError("TTS_FAILED", "语音合成服务返回了无效音频")
            os.replace(temp_path, path)
        except TTSGatewayError:
            raise
        except Exception as exc:
            raise TTSGatewayError("TTS_FAILED", "语音生成失败，请稍后再试") from exc
        finally:
            temp_path.unlink(missing_ok=True)
        return f"/static/chat-audio/{filename}"

    @staticmethod
    def _extension(response_format: str) -> str | None:
        return {
            "mp3": ".mp3",
            "wav": ".wav",
            "opus": ".opus",
            "aac": ".aac",
            "flac": ".flac",
            "pcm": ".pcm",
        }.get(response_format)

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
        raise TTSGatewayError("TTS_FAILED", "无法写入语音合成响应")

    @staticmethod
    def _valid_audio(path: Path, response_format: str) -> bool:
        try:
            size = path.stat().st_size
            with path.open("rb") as handle:
                header = handle.read(64)
        except OSError:
            return False
        if size <= 0:
            return False
        if response_format == "mp3":
            header_valid = header.startswith(b"ID3") or (
                len(header) >= 2 and header[0] == 0xFF and (header[1] & 0xE0) == 0xE0
            )
        elif response_format == "wav":
            header_valid = len(header) >= 12 and header[:4] in {b"RIFF", b"RF64"} and header[8:12] == b"WAVE"
        elif response_format == "opus":
            header_valid = header.startswith(b"OggS") and b"OpusHead" in header
        elif response_format == "aac":
            header_valid = len(header) >= 2 and header[0] == 0xFF and (header[1] & 0xF6) == 0xF0
        elif response_format == "flac":
            header_valid = header.startswith(b"fLaC")
        elif response_format == "pcm":
            return size >= 2
        else:
            return False
        if not header_valid:
            return False

        command = [
            MEDIA_FFPROBE_BINARY,
            "-v",
            "error",
            "-show_entries",
            "format=duration:stream=codec_type,duration",
            "-of",
            "json",
            str(path),
        ]
        try:
            result = subprocess.run(
                command,
                capture_output=True,
                check=False,
                text=True,
                timeout=MEDIA_FFPROBE_TIMEOUT_SECONDS,
            )
            payload = json.loads(result.stdout) if result.returncode == 0 else {}
        except (FileNotFoundError, subprocess.TimeoutExpired, json.JSONDecodeError, OSError):
            return False
        streams = payload.get("streams") or []
        if not streams or any(item.get("codec_type") != "audio" for item in streams):
            return False
        durations = [payload.get("format", {}).get("duration")]
        durations.extend(item.get("duration") for item in streams)
        for value in durations:
            try:
                if float(value) > 0:
                    return True
            except (TypeError, ValueError):
                continue
        return False
