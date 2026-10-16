"""Resolve user-owned chat media without accepting arbitrary URLs or paths."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import re
from urllib.parse import unquote, urlsplit

from PIL import Image, UnidentifiedImageError

from app.config import MEDIA_MAX_AUDIO_BYTES, MEDIA_MAX_IMAGE_BYTES, MEDIA_MAX_IMAGE_PIXELS, MEDIA_MAX_VIDEO_BYTES


STATIC_DIR = Path(__file__).resolve().parents[2] / "static"
CHAT_IMAGE_DIR = STATIC_DIR / "chat-images"
CHAT_AUDIO_DIR = STATIC_DIR / "chat-audio"
CHAT_VIDEO_DIR = STATIC_DIR / "chat-videos"

_IMAGE_FORMATS = {
    "JPEG": (".jpg", "image/jpeg"),
    "PNG": (".png", "image/png"),
    "WEBP": (".webp", "image/webp"),
}
_AUDIO_TYPES = {
    ".aac": "audio/aac",
    ".amr": "audio/amr",
    ".flac": "audio/flac",
    ".m4a": "audio/mp4",
    ".mp3": "audio/mpeg",
    ".ogg": "audio/ogg",
    ".opus": "audio/ogg",
    ".wav": "audio/wav",
    ".webm": "audio/webm",
}
_VIDEO_TYPES = {
    ".mp4": "video/mp4",
    ".mov": "video/quicktime",
    ".webm": "video/webm",
    ".mkv": "video/x-matroska",
}


class ChatMediaError(ValueError):
    def __init__(self, message: str, code: str = "MEDIA_INVALID") -> None:
        super().__init__(message)
        self.code = code
        self.message = message


@dataclass(frozen=True, slots=True)
class MediaAsset:
    path: Path
    mime_type: str
    size: int
    relative_url: str
    message_type: str

    def read_bytes(self) -> bytes:
        return self.path.read_bytes()


def resolve_chat_media(user_id: int, message_type: str, media_url: str) -> MediaAsset:
    """Resolve an uploaded media URL to a verified, user-owned local file."""
    if not isinstance(user_id, int) or isinstance(user_id, bool) or user_id <= 0:
        raise ChatMediaError("无效的媒体所有者")
    if message_type not in {"image", "voice", "video"}:
        raise ChatMediaError("不支持的媒体消息类型")
    if not isinstance(media_url, str) or not media_url:
        raise ChatMediaError("媒体地址不能为空")
    if "\\" in media_url or any(ord(char) < 32 for char in media_url):
        raise ChatMediaError("媒体地址格式无效")

    parsed = urlsplit(media_url)
    if parsed.scheme or parsed.netloc or parsed.query or parsed.fragment:
        raise ChatMediaError("仅允许站内媒体地址")
    if unquote(parsed.path) != parsed.path:
        raise ChatMediaError("媒体地址不能包含编码路径")

    if message_type == "image":
        directory = CHAT_IMAGE_DIR
        url_prefix = "/static/chat-images/"
        filename_pattern = re.compile(rf"chat_{user_id}_[0-9a-f]{{32}}\.(?:jpg|png|webp)")
        max_bytes = MEDIA_MAX_IMAGE_BYTES
    elif message_type == "voice":
        directory = CHAT_AUDIO_DIR
        url_prefix = "/static/chat-audio/"
        filename_pattern = re.compile(
            rf"voice_{user_id}_[0-9a-f]{{32}}\.(?:aac|amr|flac|m4a|mp3|ogg|opus|wav|webm)"
        )
        max_bytes = MEDIA_MAX_AUDIO_BYTES
    else:
        directory = CHAT_VIDEO_DIR
        url_prefix = "/static/chat-videos/"
        filename_pattern = re.compile(
            rf"video_{user_id}_[0-9a-f]{{32}}\.(?:mp4|mov|webm|mkv)"
        )
        max_bytes = MEDIA_MAX_VIDEO_BYTES

    if not parsed.path.startswith(url_prefix):
        raise ChatMediaError("媒体目录与消息类型不匹配")
    filename = parsed.path.removeprefix(url_prefix)
    if not filename or "/" in filename or not filename_pattern.fullmatch(filename):
        raise ChatMediaError("媒体文件名或所有者无效")

    root = directory.resolve()
    candidate = directory / filename
    if candidate.is_symlink():
        raise ChatMediaError("不允许使用符号链接媒体")
    try:
        resolved = candidate.resolve(strict=True)
        resolved.relative_to(root)
    except (FileNotFoundError, RuntimeError, ValueError) as exc:
        raise ChatMediaError("媒体文件不存在或路径无效") from exc
    if not resolved.is_file():
        raise ChatMediaError("媒体文件不存在")

    size = resolved.stat().st_size
    if size <= 0 or size > max_bytes:
        raise ChatMediaError("媒体文件大小无效")

    if message_type == "image":
        mime_type = _verify_image(resolved)
    elif message_type == "voice":
        mime_type = _verify_audio_header(resolved)
    else:
        mime_type = _verify_video_header(resolved)
    return MediaAsset(
        path=resolved,
        mime_type=mime_type,
        size=size,
        relative_url=parsed.path,
        message_type=message_type,
    )


def _verify_image(path: Path) -> str:
    try:
        with Image.open(path) as image:
            image_format = str(image.format or "").upper()
            width, height = image.size
            if width <= 0 or height <= 0 or width * height > MEDIA_MAX_IMAGE_PIXELS:
                raise ChatMediaError("图片像素尺寸无效")
            expected_ext, mime_type = _IMAGE_FORMATS.get(image_format, (None, None))
            if expected_ext is None or path.suffix.lower() != expected_ext:
                raise ChatMediaError("图片格式与扩展名不一致")
            image.verify()
            return mime_type
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError) as exc:
        raise ChatMediaError("图片文件内容无效") from exc


def _verify_audio_header(path: Path) -> str:
    ext = path.suffix.lower()
    mime_type = _AUDIO_TYPES.get(ext)
    if not mime_type:
        raise ChatMediaError("不支持的音频格式")
    header = path.read_bytes()[:64]
    valid = {
        ".aac": len(header) >= 2 and header[0] == 0xFF and (header[1] & 0xF6) == 0xF0,
        ".amr": header.startswith((b"#!AMR\n", b"#!AMR-WB\n")),
        ".flac": header.startswith(b"fLaC"),
        ".m4a": len(header) >= 12 and header[4:8] == b"ftyp",
        ".mp3": header.startswith(b"ID3") or (len(header) >= 2 and header[0] == 0xFF and (header[1] & 0xE0) == 0xE0),
        ".ogg": header.startswith(b"OggS"),
        ".opus": header.startswith(b"OggS") and b"OpusHead" in header,
        ".wav": len(header) >= 12 and header[:4] in {b"RIFF", b"RF64"} and header[8:12] == b"WAVE",
        ".webm": header.startswith(b"\x1aE\xdf\xa3"),
    }.get(ext, False)
    if not valid:
        raise ChatMediaError("音频格式与文件内容不一致")
    return mime_type


def _verify_video_header(path: Path) -> str:
    ext = path.suffix.lower()
    mime_type = _VIDEO_TYPES.get(ext)
    if not mime_type:
        raise ChatMediaError("不支持的视频格式")
    header = path.read_bytes()[:64]
    if ext in {".mp4", ".mov"}:
        valid = len(header) >= 12 and header[4:8] == b"ftyp"
    elif ext == ".webm" or ext == ".mkv":
        valid = header.startswith(b"\x1aE\xdf\xa3")
    else:
        valid = False
    if not valid:
        raise ChatMediaError("视频格式与文件内容不一致")
    return mime_type
