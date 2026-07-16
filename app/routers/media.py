"""Authenticated upload and generation routes for chat media."""

from __future__ import annotations

import asyncio
import json
import os
from pathlib import Path
import subprocess
import uuid

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from PIL import Image, ImageOps, UnidentifiedImageError

from app.config import (
    MEDIA_FFPROBE_BINARY,
    MEDIA_FFPROBE_TIMEOUT_SECONDS,
    MEDIA_MAX_AUDIO_BYTES,
    MEDIA_MAX_AUDIO_DURATION_SECONDS,
    MEDIA_MAX_IMAGE_BYTES,
    MEDIA_MAX_IMAGE_PIXELS,
    MEDIA_MAX_VIDEO_BYTES,
    MEDIA_MAX_VIDEO_DURATION_SECONDS,
    MEDIA_UPLOAD_CHUNK_SIZE,
)
from app.image.gateway import ImageGateway, ImageGatewayError
from app.infra.chat_media import CHAT_AUDIO_DIR, CHAT_IMAGE_DIR, CHAT_VIDEO_DIR
from app.schemas import ImageUploadResponse, VoiceOptionResponse
from app.tts.providers import list_voice_options
from app.utils.auth import get_current_user


router = APIRouter(prefix="/media", tags=["媒体"])

_IMAGE_INPUT_FORMATS = {"JPEG", "PNG", "WEBP", "GIF", "BMP"}
_IMAGE_INPUT_MIMES = {
    "JPEG": {"image/jpeg", "image/jpg"},
    "PNG": {"image/png"},
    "WEBP": {"image/webp"},
    "GIF": {"image/gif"},
    "BMP": {"image/bmp", "image/x-ms-bmp"},
}
_AUDIO_MIMES = {
    ".aac": {"audio/aac", "audio/x-aac"},
    ".amr": {"audio/amr", "audio/amr-wb"},
    ".flac": {"audio/flac", "audio/x-flac"},
    ".m4a": {"audio/mp4", "audio/m4a", "audio/x-m4a"},
    ".mp3": {"audio/mpeg", "audio/mp3"},
    ".ogg": {"audio/ogg", "audio/opus"},
    ".opus": {"audio/ogg", "audio/opus"},
    ".wav": {"audio/wav", "audio/wave", "audio/x-wav"},
    ".webm": {"audio/webm"},
}
_VIDEO_MIMES = {
    ".mp4": {"video/mp4"},
    ".mov": {"video/quicktime", "video/mp4"},
    ".webm": {"video/webm"},
    ".mkv": {"video/x-matroska", "video/webm"},
}


class MediaUploadError(Exception):
    def __init__(self, status_code: int, message: str) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.message = message


@router.get("/voices", response_model=list[VoiceOptionResponse])
def list_voices(user_id: int = Depends(get_current_user)):
    return list_voice_options()


@router.post("/images", response_model=ImageUploadResponse, status_code=201)
async def upload_chat_image(
    file: UploadFile = File(...),
    user_id: int = Depends(get_current_user),
):
    content_type = (file.content_type or "").lower().split(";", 1)[0].strip()
    if not content_type.startswith("image/") or content_type in {
        "image/svg+xml",
        "image/heic",
        "image/heif",
        "image/avif",
    }:
        raise HTTPException(status_code=400, detail="不支持的图片格式")

    raw_path = CHAT_IMAGE_DIR / f".{uuid.uuid4().hex}.upload"
    encoded_path: Path | None = None
    try:
        CHAT_IMAGE_DIR.mkdir(parents=True, exist_ok=True)
        await _stream_upload(file, raw_path, MEDIA_MAX_IMAGE_BYTES, "图片")
        encoded_path, extension = await asyncio.to_thread(_sanitize_image, raw_path, content_type)
        filename = f"chat_{user_id}_{uuid.uuid4().hex}{extension}"
        final_path = CHAT_IMAGE_DIR / filename
        os.replace(encoded_path, final_path)
        encoded_path = None
        return ImageUploadResponse(url=f"/static/chat-images/{filename}")
    except MediaUploadError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc
    finally:
        await file.close()
        _unlink_quietly(raw_path)
        if encoded_path is not None:
            _unlink_quietly(encoded_path)


@router.post("/audio", response_model=ImageUploadResponse, status_code=201)
async def upload_chat_audio(
    file: UploadFile = File(...),
    user_id: int = Depends(get_current_user),
):
    content_type = (file.content_type or "").lower().split(";", 1)[0].strip()
    if not content_type.startswith("audio/"):
        raise HTTPException(status_code=400, detail="仅支持音频文件")

    raw_path = CHAT_AUDIO_DIR / f".{uuid.uuid4().hex}.upload"
    try:
        CHAT_AUDIO_DIR.mkdir(parents=True, exist_ok=True)
        await _stream_upload(file, raw_path, MEDIA_MAX_AUDIO_BYTES, "音频")
        extension = await asyncio.to_thread(_probe_audio, raw_path, content_type)
        filename = f"voice_{user_id}_{uuid.uuid4().hex}{extension}"
        final_path = CHAT_AUDIO_DIR / filename
        os.replace(raw_path, final_path)
        return ImageUploadResponse(url=f"/static/chat-audio/{filename}")
    except MediaUploadError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc
    finally:
        await file.close()
        _unlink_quietly(raw_path)


@router.post("/videos", response_model=ImageUploadResponse, status_code=201)
async def upload_chat_video(
    file: UploadFile = File(...),
    user_id: int = Depends(get_current_user),
):
    content_type = (file.content_type or "").lower().split(";", 1)[0].strip()
    if not content_type.startswith("video/"):
        raise HTTPException(status_code=400, detail="仅支持视频文件")

    raw_path = CHAT_VIDEO_DIR / f".{uuid.uuid4().hex}.upload"
    try:
        CHAT_VIDEO_DIR.mkdir(parents=True, exist_ok=True)
        await _stream_upload(file, raw_path, MEDIA_MAX_VIDEO_BYTES, "视频")
        extension = await asyncio.to_thread(_probe_video, raw_path, content_type)
        filename = f"video_{user_id}_{uuid.uuid4().hex}{extension}"
        final_path = CHAT_VIDEO_DIR / filename
        os.replace(raw_path, final_path)
        return ImageUploadResponse(url=f"/static/chat-videos/{filename}")
    except MediaUploadError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc
    finally:
        await file.close()
        _unlink_quietly(raw_path)


@router.post("/images/generate", response_model=ImageUploadResponse)
def generate_chat_image(
    prompt: str = Form(...),
    user_id: int = Depends(get_current_user),
):
    try:
        url = ImageGateway().generate(prompt, user_id)
    except ImageGatewayError as exc:
        status_code = 429 if exc.code == "IMAGE_RATE_LIMITED" else (
            400 if exc.code in {"IMAGE_GENERATION_UNAVAILABLE", "IMAGE_PROMPT_INVALID"} else 502
        )
        raise HTTPException(status_code=status_code, detail=exc.message) from exc
    return ImageUploadResponse(url=url)


async def _stream_upload(file: UploadFile, path: Path, max_bytes: int, label: str) -> int:
    total = 0
    try:
        with path.open("xb") as output:
            while True:
                chunk = await file.read(MEDIA_UPLOAD_CHUNK_SIZE)
                if not chunk:
                    break
                total += len(chunk)
                if total > max_bytes:
                    raise MediaUploadError(413, f"{label}过大")
                output.write(chunk)
    except MediaUploadError:
        raise
    except OSError as exc:
        raise MediaUploadError(500, f"{label}保存失败") from exc
    if total <= 0:
        raise MediaUploadError(400, f"{label}文件为空")
    return total


def _sanitize_image(raw_path: Path, content_type: str) -> tuple[Path, str]:
    encoded_path = raw_path.with_suffix(".encoded")
    try:
        with Image.open(raw_path) as source:
            image_format = str(source.format or "").upper()
            if image_format not in _IMAGE_INPUT_FORMATS:
                raise MediaUploadError(400, "不支持的图片格式")
            if content_type != "image/*" and content_type not in _IMAGE_INPUT_MIMES[image_format]:
                raise MediaUploadError(400, "图片 MIME 类型与文件内容不一致")
            width, height = source.size
            if width <= 0 or height <= 0 or width * height > MEDIA_MAX_IMAGE_PIXELS:
                raise MediaUploadError(400, "图片像素尺寸过大或无效")
            source.seek(0)
            source.load()
            normalized = ImageOps.exif_transpose(source)
            if image_format == "JPEG":
                output = normalized.convert("RGB")
                output_format, extension = "JPEG", ".jpg"
                save_options = {"quality": 90, "optimize": True}
            elif image_format == "WEBP":
                mode = "RGBA" if "A" in normalized.getbands() else "RGB"
                output = normalized.convert(mode)
                output_format, extension = "WEBP", ".webp"
                save_options = {"quality": 90, "method": 4}
            else:
                mode = "RGBA" if "A" in normalized.getbands() or "transparency" in source.info else "RGB"
                output = normalized.convert(mode)
                output_format, extension = "PNG", ".png"
                save_options = {"optimize": True}
            try:
                output.save(encoded_path, format=output_format, **save_options)
            finally:
                output.close()
    except MediaUploadError:
        _unlink_quietly(encoded_path)
        raise
    except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError) as exc:
        _unlink_quietly(encoded_path)
        raise MediaUploadError(400, "图片文件内容无效") from exc

    size = encoded_path.stat().st_size if encoded_path.exists() else 0
    if size <= 0:
        _unlink_quietly(encoded_path)
        raise MediaUploadError(400, "图片文件内容无效")
    if size > MEDIA_MAX_IMAGE_BYTES:
        _unlink_quietly(encoded_path)
        raise MediaUploadError(413, "处理后的图片过大")
    return encoded_path, extension


def _probe_audio(path: Path, content_type: str) -> str:
    command = [
        MEDIA_FFPROBE_BINARY,
        "-v",
        "error",
        "-show_entries",
        "format=format_name,duration:stream=codec_type,codec_name,duration",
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
    except FileNotFoundError as exc:
        raise MediaUploadError(503, "音频检查服务不可用") from exc
    except subprocess.TimeoutExpired as exc:
        raise MediaUploadError(400, "音频文件检查超时") from exc
    if result.returncode != 0:
        raise MediaUploadError(400, "音频文件内容无效")
    try:
        payload = json.loads(result.stdout)
    except json.JSONDecodeError as exc:
        raise MediaUploadError(400, "音频文件内容无效") from exc

    streams = payload.get("streams") or []
    audio_streams = [item for item in streams if item.get("codec_type") == "audio"]
    video_streams = [item for item in streams if item.get("codec_type") == "video"]
    if not audio_streams:
        raise MediaUploadError(400, "文件中未检测到音频流")
    if video_streams:
        raise MediaUploadError(400, "音频文件不能包含视频流")
    duration_values = [payload.get("format", {}).get("duration")]
    duration_values.extend(item.get("duration") for item in audio_streams)
    durations: list[float] = []
    for value in duration_values:
        try:
            parsed = float(value)
        except (TypeError, ValueError):
            continue
        if parsed > 0:
            durations.append(parsed)
    if not durations:
        raise MediaUploadError(400, "无法读取音频时长")
    if max(durations) > MEDIA_MAX_AUDIO_DURATION_SECONDS:
        raise MediaUploadError(413, "音频时长超过限制")

    format_name = str(payload.get("format", {}).get("format_name") or "").lower()
    codecs = {str(item.get("codec_name") or "").lower() for item in audio_streams}
    extension = _audio_extension(format_name, codecs)
    if not extension or content_type not in _AUDIO_MIMES.get(extension, set()):
        raise MediaUploadError(400, "音频 MIME 类型与文件内容不一致")
    return extension


def _probe_video(path: Path, content_type: str) -> str:
    payload = _ffprobe_payload(path, "视频")
    streams = payload.get("streams") or []
    video_streams = [item for item in streams if item.get("codec_type") == "video"]
    if not video_streams:
        raise MediaUploadError(400, "文件中未检测到视频流")
    duration_values = [payload.get("format", {}).get("duration")]
    duration_values.extend(item.get("duration") for item in video_streams)
    durations: list[float] = []
    for value in duration_values:
        try:
            parsed = float(value)
        except (TypeError, ValueError):
            continue
        if parsed > 0:
            durations.append(parsed)
    if not durations:
        raise MediaUploadError(400, "无法读取视频时长")
    if max(durations) > MEDIA_MAX_VIDEO_DURATION_SECONDS:
        raise MediaUploadError(413, "视频时长超过限制")

    format_name = str(payload.get("format", {}).get("format_name") or "").lower()
    extension = _video_extension(format_name)
    if not extension or content_type not in _VIDEO_MIMES.get(extension, set()):
        raise MediaUploadError(400, "视频 MIME 类型与文件内容不一致")
    return extension


def _ffprobe_payload(path: Path, label: str) -> dict:
    command = [
        MEDIA_FFPROBE_BINARY,
        "-v",
        "error",
        "-show_entries",
        "format=format_name,duration:stream=codec_type,codec_name,duration",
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
    except FileNotFoundError as exc:
        raise MediaUploadError(503, f"{label}检查服务不可用") from exc
    except subprocess.TimeoutExpired as exc:
        raise MediaUploadError(400, f"{label}文件检查超时") from exc
    if result.returncode != 0:
        raise MediaUploadError(400, f"{label}文件内容无效")
    try:
        return json.loads(result.stdout)
    except json.JSONDecodeError as exc:
        raise MediaUploadError(400, f"{label}文件内容无效") from exc


def _audio_extension(format_name: str, codecs: set[str]) -> str | None:
    formats = set(format_name.split(","))
    if "wav" in formats:
        return ".wav"
    if "mp3" in formats:
        return ".mp3"
    if "flac" in formats:
        return ".flac"
    if "amr" in formats:
        return ".amr"
    if "aac" in formats:
        return ".aac"
    if "ogg" in formats:
        return ".opus" if "opus" in codecs else ".ogg"
    if "webm" in formats or "matroska" in formats:
        return ".webm"
    if formats.intersection({"mov", "mp4", "m4a", "3gp", "3g2", "mj2"}):
        return ".m4a"
    return None


def _video_extension(format_name: str) -> str | None:
    formats = set(format_name.split(","))
    if "webm" in formats:
        return ".webm"
    if "matroska" in formats:
        return ".mkv"
    if "mov" in formats and "mp4" not in formats:
        return ".mov"
    if formats.intersection({"mov", "mp4", "m4a", "3gp", "3g2", "mj2"}):
        return ".mp4"
    return None


def _unlink_quietly(path: Path) -> None:
    try:
        path.unlink(missing_ok=True)
    except OSError:
        pass
