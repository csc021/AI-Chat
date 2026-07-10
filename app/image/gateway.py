"""Image generation gateway that only accepts inline provider output."""

from __future__ import annotations

import base64
import binascii
from io import BytesIO
import os
from pathlib import Path
import time
from typing import Callable
import uuid

from openai import OpenAI
from PIL import Image, UnidentifiedImageError

from app.config import (
    IMAGE_API_KEY,
    IMAGE_BASE_URL,
    IMAGE_MAX_OUTPUT_BYTES,
    IMAGE_MAX_OUTPUT_PIXELS,
    IMAGE_MAX_PROMPT_CHARS,
    IMAGE_MODEL,
    IMAGE_RATE_LIMIT_PER_MINUTE,
    IMAGE_TIMEOUT_SECONDS,
)
from app.infra.redis_client import redis_client


IMAGE_DIR = Path(__file__).resolve().parents[2] / "static" / "chat-images"


class ImageGatewayError(Exception):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


class ImageGateway:
    def __init__(
        self,
        client: OpenAI | None = None,
        rate_limiter: Callable[[int], None] | None = None,
    ) -> None:
        self._client = client
        self._rate_limiter = rate_limiter or self._enforce_rate_limit

    @property
    def available(self) -> bool:
        return bool(IMAGE_API_KEY and IMAGE_MODEL)

    def generate(self, prompt: str, user_id: int) -> str:
        clean_prompt = (prompt or "").strip()
        if not self.available:
            raise ImageGatewayError("IMAGE_GENERATION_UNAVAILABLE", "当前未配置图像生成模型")
        if not isinstance(user_id, int) or isinstance(user_id, bool) or user_id <= 0:
            raise ImageGatewayError("IMAGE_PROMPT_INVALID", "无效的用户")
        if not clean_prompt or len(clean_prompt) > IMAGE_MAX_PROMPT_CHARS:
            raise ImageGatewayError("IMAGE_PROMPT_INVALID", "图片描述为空或过长")
        self._rate_limiter(user_id)

        client = self._client or OpenAI(
            api_key=IMAGE_API_KEY,
            base_url=IMAGE_BASE_URL,
            timeout=IMAGE_TIMEOUT_SECONDS,
        )
        try:
            response = client.images.generate(
                model=IMAGE_MODEL,
                prompt=clean_prompt,
                size="1024x1024",
                n=1,
                response_format="b64_json",
                timeout=IMAGE_TIMEOUT_SECONDS,
            )
            encoded = response.data[0].b64_json if response.data else None
        except Exception as exc:
            raise ImageGatewayError("IMAGE_GENERATION_FAILED", "图片生成失败，请稍后再试") from exc
        if not encoded:
            # Deliberately reject provider URLs: generated media is never fetched remotely.
            raise ImageGatewayError("IMAGE_GENERATION_FAILED", "图片生成服务未返回可保存的图片")
        try:
            raw = base64.b64decode(encoded, validate=True)
        except (binascii.Error, ValueError) as exc:
            raise ImageGatewayError("IMAGE_GENERATION_FAILED", "图片生成服务返回了无效数据") from exc
        if not raw or len(raw) > IMAGE_MAX_OUTPUT_BYTES:
            raise ImageGatewayError("IMAGE_GENERATION_FAILED", "图片生成结果大小无效")

        filename = f"generated_{user_id}_{uuid.uuid4().hex}.png"
        IMAGE_DIR.mkdir(parents=True, exist_ok=True)
        final_path = IMAGE_DIR / filename
        temp_path = IMAGE_DIR / f".{filename}.{uuid.uuid4().hex}.part"
        try:
            self._write_normalized_png(raw, temp_path)
            os.replace(temp_path, final_path)
        except ImageGatewayError:
            raise
        except OSError as exc:
            raise ImageGatewayError("IMAGE_GENERATION_FAILED", "图片生成结果保存失败") from exc
        finally:
            temp_path.unlink(missing_ok=True)
        return f"/static/chat-images/{filename}"

    @staticmethod
    def _enforce_rate_limit(user_id: int) -> None:
        window = int(time.time() // 60)
        count = redis_client.incr(
            f"rl:image-generation:{user_id}:{window}",
            ex=65,
        )
        if count > IMAGE_RATE_LIMIT_PER_MINUTE:
            raise ImageGatewayError("IMAGE_RATE_LIMITED", "图片生成过于频繁，请稍后再试")

    @staticmethod
    def _write_normalized_png(raw: bytes, path: Path) -> None:
        try:
            with Image.open(BytesIO(raw)) as source:
                width, height = source.size
                if width <= 0 or height <= 0 or width * height > IMAGE_MAX_OUTPUT_PIXELS:
                    raise ImageGatewayError("IMAGE_GENERATION_FAILED", "图片生成结果像素尺寸无效")
                source.load()
                mode = "RGBA" if "A" in source.getbands() else "RGB"
                output = source.convert(mode)
                try:
                    output.save(path, format="PNG", optimize=True)
                finally:
                    output.close()
        except ImageGatewayError:
            raise
        except (UnidentifiedImageError, OSError, Image.DecompressionBombError) as exc:
            raise ImageGatewayError("IMAGE_GENERATION_FAILED", "图片生成服务返回了无效图片") from exc
        if not path.exists() or path.stat().st_size <= 0:
            raise ImageGatewayError("IMAGE_GENERATION_FAILED", "图片生成结果保存失败")
