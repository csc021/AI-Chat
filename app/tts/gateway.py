"""Text-to-speech gateway."""

from __future__ import annotations

import base64
import hashlib
import inspect
import json
import os
from pathlib import Path
import subprocess
import uuid
import wave
from typing import Any

import httpx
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
        self.last_spoken_text: str | None = None

    @property
    def available(self) -> bool:
        provider = (TTS_PROVIDER or "").strip().lower()
        if provider in {"qwen", "qwen-omni", "qwen_omni"}:
            return bool(self.enabled and self._qwen_api_key() and self._qwen_model())
        return bool(self.enabled and TTS_API_KEY and TTS_MODEL)

    def synthesize(self, text: str, voice_id: str | None = None, response_format: str = "mp3") -> str:
        clean_text = (text or "").strip()
        if not self.available:
            raise TTSGatewayError("AI_VOICE_UNAVAILABLE", "当前未配置语音合成服务")
        if not clean_text or len(clean_text) > TTS_MAX_TEXT_CHARS:
            raise TTSGatewayError("TTS_FAILED", "语音内容为空或过长")
        self.last_spoken_text = None
        provider = (TTS_PROVIDER or "").strip().lower()
        if provider not in {"openai", "openai-compatible", "ggapi", "alibaba", "dashscope", "qwen", "qwen-omni", "qwen_omni"}:
            raise TTSGatewayError("AI_VOICE_UNAVAILABLE", "当前 TTS 提供商不受支持")
        if provider in {"qwen", "qwen-omni", "qwen_omni"}:
            response_format = "wav"
            model = self._qwen_model()
        else:
            model = TTS_MODEL
        extension = self._extension(response_format)
        if extension is None:
            raise TTSGatewayError("TTS_FAILED", "不支持的语音输出格式")

        voice = resolve_voice_id(voice_id)
        provider_voice = voice.provider_voice
        if provider in {"qwen", "qwen-omni", "qwen_omni"}:
            provider_voice = self._qwen_voice(provider_voice)
        cache_version = "qwen-read-exact-v1" if provider in {"qwen", "qwen-omni", "qwen_omni"} else "default"
        digest = hashlib.sha256(
            f"{cache_version}|{provider}|{model}|{provider_voice}|{response_format}|{clean_text}".encode("utf-8")
        ).hexdigest()[:32]
        filename = f"ai_voice_{digest}{extension}"
        AUDIO_DIR.mkdir(parents=True, exist_ok=True)
        path = AUDIO_DIR / filename
        text_path = path.with_suffix(path.suffix + ".txt")
        if path.exists() and self._valid_audio(path, response_format):
            self.last_spoken_text = (
                text_path.read_text(encoding="utf-8").strip()
                if text_path.exists()
                else clean_text
            ) or clean_text
            return f"/static/chat-audio/{filename}"

        temp_path = AUDIO_DIR / f".{filename}.{uuid.uuid4().hex}.part"
        try:
            if provider in {"qwen", "qwen-omni", "qwen_omni"}:
                self.last_spoken_text = self._synthesize_qwen_omni(clean_text, provider_voice, temp_path) or clean_text
            elif provider in {"alibaba", "dashscope"}:
                self._synthesize_alibaba(clean_text, provider_voice, response_format, temp_path)
                self.last_spoken_text = clean_text
            else:
                client = self._client or OpenAI(
                    api_key=TTS_API_KEY,
                    base_url=TTS_BASE_URL,
                    timeout=TTS_TIMEOUT_SECONDS,
                )
                response = client.audio.speech.create(
                    model=model,
                    voice=provider_voice,
                    input=clean_text,
                    response_format=response_format,
                    timeout=TTS_TIMEOUT_SECONDS,
                )
                self._write_response(response, temp_path)
                self.last_spoken_text = clean_text
            if not self._valid_audio(temp_path, response_format):
                raise TTSGatewayError("TTS_FAILED", "语音合成服务返回了无效音频")
            os.replace(temp_path, path)
            if self.last_spoken_text:
                text_path.write_text(self.last_spoken_text, encoding="utf-8")
        except TTSGatewayError:
            raise
        except Exception as exc:
            raise TTSGatewayError("TTS_FAILED", "语音生成失败，请稍后再试") from exc
        finally:
            temp_path.unlink(missing_ok=True)
        return f"/static/chat-audio/{filename}"

    def _synthesize_qwen_omni(self, text: str, voice: str, path: Path) -> str:
        api_key = self._qwen_api_key()
        base_url = self._qwen_base_url()
        model = self._qwen_model()
        if not api_key or not base_url or not model:
            raise TTSGatewayError("AI_VOICE_UNAVAILABLE", "未配置千问语音生成模型")
        client = self._client or OpenAI(
            api_key=api_key,
            base_url=base_url,
            timeout=TTS_TIMEOUT_SECONDS,
        )
        try:
            response = client.chat.completions.create(
                model=model,
                messages=[
                    {
                        "role": "system",
                        "content": (
                            "你是语音朗读器。必须逐字朗读用户提供的文本，不得回答、改写、补充、"
                            "解释或加入开场白和结束语。"
                        ),
                    },
                    {
                        "role": "user",
                        "content": text,
                    }
                ],
                temperature=0,
                modalities=["text", "audio"],
                audio={"voice": voice, "format": "wav"},
                stream=True,
                stream_options={"include_usage": True},
                extra_body={"enable_thinking": False} if "qwen3-omni" in model.lower() else None,
                timeout=TTS_TIMEOUT_SECONDS,
            )
            audio_base64_parts: list[str] = []
            text_parts: list[str] = []
            for chunk in response:
                if not getattr(chunk, "choices", None):
                    continue
                delta = chunk.choices[0].delta
                content = getattr(delta, "content", None)
                if isinstance(content, str) and content:
                    text_parts.append(content)
                data = _audio_delta_data(getattr(delta, "audio", None))
                if data:
                    audio_base64_parts.append(data)
            if not audio_base64_parts:
                raise TTSGatewayError("TTS_FAILED", "千问未返回语音音频")
            pcm_bytes = base64.b64decode("".join(audio_base64_parts))
            self._write_wav_pcm(path, pcm_bytes)
            return "".join(text_parts).strip() or text
        except TTSGatewayError:
            raise
        except Exception as exc:
            raise TTSGatewayError("TTS_FAILED", "千问语音生成失败") from exc

    def _synthesize_alibaba(self, text: str, voice: str, response_format: str, path: Path) -> None:
        if not TTS_API_KEY:
            raise TTSGatewayError("AI_VOICE_UNAVAILABLE", "未配置 TTS_API_KEY")
        try:
            import dashscope
            from dashscope.audio.tts import SpeechSynthesizer
        except ImportError as exc:
            raise TTSGatewayError("AI_VOICE_UNAVAILABLE", "缺少 dashscope 依赖") from exc

        dashscope.api_key = TTS_API_KEY
        try:
            response = _call_dashscope_tts(
                SpeechSynthesizer,
                model=TTS_MODEL,
                text=text,
                voice=voice,
                response_format=response_format,
            )
            self._write_response(response, path)
        except TTSGatewayError:
            raise
        except Exception as exc:
            raise TTSGatewayError("TTS_FAILED", "阿里云语音合成失败") from exc

    @staticmethod
    def _write_wav_pcm(path: Path, pcm_bytes: bytes) -> None:
        if not pcm_bytes:
            raise TTSGatewayError("TTS_FAILED", "语音合成服务返回了空音频")
        sample_rate = int(os.getenv("TTS_QWEN_SAMPLE_RATE", "24000"))
        channels = int(os.getenv("TTS_QWEN_CHANNELS", "1"))
        sample_width = int(os.getenv("TTS_QWEN_SAMPLE_WIDTH", "2"))
        with wave.open(str(path), "wb") as wav_file:
            wav_file.setnchannels(channels)
            wav_file.setsampwidth(sample_width)
            wav_file.setframerate(sample_rate)
            wav_file.writeframes(pcm_bytes)

    @staticmethod
    def _qwen_api_key() -> str:
        return (
            os.getenv("TTS_API_KEY")
            or os.getenv("QWEN_API_KEY")
            or os.getenv("LLM_MULTIMODAL_API_KEY")
            or TTS_API_KEY
            or ""
        )

    @staticmethod
    def _qwen_base_url() -> str:
        tts_base_url = (os.getenv("TTS_BASE_URL") or "").strip()
        if tts_base_url:
            return tts_base_url
        return (
            os.getenv("QWEN_BASE_URL")
            or os.getenv("LLM_MULTIMODAL_BASE_URL")
            or ""
        )

    @staticmethod
    def _qwen_model() -> str:
        tts_model = (os.getenv("TTS_MODEL") or "").strip()
        if tts_model and tts_model not in {"tts-1", "tts-1-hd"}:
            return tts_model
        return os.getenv("LLM_MULTIMODAL_AUDIO_MODEL") or os.getenv("QWEN_MODEL") or TTS_MODEL or ""

    @staticmethod
    def _qwen_voice(provider_voice: str) -> str:
        legacy_voices = {
            "alloy",
            "nova",
            "shimmer",
            "echo",
            "onyx",
            "fable",
            "longxiaochun",
            "longxiaoxia",
            "longxiaocheng",
            "longxiaobai",
        }
        if provider_voice in legacy_voices:
            return os.getenv("TTS_QWEN_DEFAULT_VOICE", "Tina")
        return provider_voice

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
        output = getattr(response, "output", None)
        audio = _nested_get(output, "audio") or _nested_get(response, "audio")
        if isinstance(audio, bytes):
            path.write_bytes(audio)
            return
        audio_url = (
            _nested_get(output, "url")
            or _nested_get(output, "audio_url")
            or _nested_get(output, "audio", "url")
            or _nested_get(response, "url")
            or _nested_get(response, "audio_url")
        )
        if isinstance(audio_url, str) and audio_url.startswith(("http://", "https://")):
            with httpx.stream("GET", audio_url, timeout=TTS_TIMEOUT_SECONDS) as stream:
                stream.raise_for_status()
                with path.open("wb") as handle:
                    for chunk in stream.iter_bytes():
                        if chunk:
                            handle.write(chunk)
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
        if response_format == "wav":
            try:
                with wave.open(str(path), "rb") as wav_file:
                    return wav_file.getnframes() > 0 and wav_file.getframerate() > 0
            except (wave.Error, OSError):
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
        except FileNotFoundError:
            return header_valid
        except (subprocess.TimeoutExpired, json.JSONDecodeError, OSError):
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


def _call_dashscope_tts(synthesizer: Any, *, model: str, text: str, voice: str, response_format: str) -> Any:
    call = getattr(synthesizer, "call", None)
    if call is None:
        raise TTSGatewayError("AI_VOICE_UNAVAILABLE", "dashscope TTS SDK 不支持语音合成")
    signature = inspect.signature(call)
    candidates = [
        {"model": model, "text": text, "voice": voice, "format": response_format},
        {"model": model, "text": text, "voice": voice, "audio_format": response_format},
        {"model": model, "text": text, "voice": voice},
        {"model": model, "text": text, "sample_rate": 24000, "format": response_format},
        {"model": model, "text": text},
    ]
    last_error: Exception | None = None
    for kwargs in candidates:
        filtered = {
            key: value
            for key, value in kwargs.items()
            if key in signature.parameters
        }
        try:
            return call(**filtered)
        except TypeError as exc:
            last_error = exc
            continue
    if last_error:
        raise last_error
    raise TTSGatewayError("TTS_FAILED", "阿里云语音合成调用失败")


def _nested_get(value: Any, *path: str) -> Any:
    current = value
    for part in path:
        if isinstance(current, dict):
            current = current.get(part)
        else:
            current = getattr(current, part, None)
        if current is None:
            return None
    return current


def _audio_delta_data(audio: Any) -> str:
    if isinstance(audio, dict):
        data = audio.get("data")
    else:
        data = getattr(audio, "data", None)
    return data if isinstance(data, str) and data else ""
