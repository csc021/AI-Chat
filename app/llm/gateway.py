"""LLM provider gateway with normalized errors, timeouts and fallback."""

from __future__ import annotations

from collections.abc import Iterable
import base64
from io import BytesIO
import os
from time import perf_counter
from typing import Any
from urllib.parse import urlparse

import httpx
from openai import APIConnectionError, APIStatusError, APITimeoutError, AuthenticationError, OpenAI, RateLimitError

from app.managers.api_pool_manager import api_pool_manager
from app.llm.providers import DEFAULT_PROVIDER, PROVIDERS

VISION_MODEL_MARKERS = (
    "gpt-4o",
    "gpt-4.1",
    "vision",
    "glm-4v",
    "glm-4.6v",
    "qwen-vl",
    "qwen2.5-vl",
    "claude-3",
    "omni",
)
AUDIO_MODEL_MARKERS = (
    "gpt-4o",
    "gpt-4.1",
    "audio",
    "realtime",
    "omni",
)


def _split_env_list(name: str) -> set[str]:
    raw = os.getenv(name, "")
    return {item.strip().lower() for item in raw.split(",") if item.strip()}


class LLMGatewayError(Exception):
    def __init__(self, code: str, message: str, provider: str | None = None) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.provider = provider


class LLMGateway:
    _vision_support_cache: dict[str, bool] = {}
    _audio_support_cache: dict[str, bool] = {}

    def __init__(self, timeout_seconds: float | None = None, fallback_provider: str | None = None) -> None:
        self.timeout_seconds = timeout_seconds or float(os.getenv("LLM_TIMEOUT_SECONDS", "45"))
        self.fallback_provider = fallback_provider or os.getenv("LLM_FALLBACK_PROVIDER") or None

    def resolve_provider(
        self,
        requested_provider: str | None,
        api_key: str | None = None,
        api_endpoint: str | None = None,
        model: str | None = None,
    ) -> tuple[str, OpenAI, str]:
        if requested_provider == "custom":
            if not api_key or not api_endpoint:
                raise LLMGatewayError("LLM_AUTH_FAILED", "自定义模型配置不完整", "custom")
            return "custom", OpenAI(api_key=api_key, base_url=api_endpoint, timeout=self.timeout_seconds), model or "custom-model"

        provider = requested_provider or DEFAULT_PROVIDER
        if provider not in PROVIDERS:
            raise LLMGatewayError("LLM_PROVIDER_NOT_FOUND", f"不支持的模型提供商: {provider}", provider)
        cfg = PROVIDERS[provider]
        if not cfg.get("api_key"):
            raise LLMGatewayError("LLM_AUTH_FAILED", f"{provider} 未配置 API Key", provider)
        return provider, self._client(provider), model or cfg["model"]

    def chat(self, messages: list[dict], provider: str, client: OpenAI, model: str) -> tuple[str, dict[str, int | None]]:
        started = perf_counter()
        try:
            response = client.chat.completions.create(
                model=model,
                messages=messages,
                temperature=0.7,
                max_tokens=4096,
                timeout=self.timeout_seconds,
            )
            usage = getattr(response, "usage", None)
            text = response.choices[0].message.content or ""
            return text, {
                "prompt_tokens": getattr(usage, "prompt_tokens", None),
                "completion_tokens": getattr(usage, "completion_tokens", None),
                "latency_ms": int((perf_counter() - started) * 1000),
            }
        except Exception as exc:
            if self._can_fallback(provider):
                fallback_provider, fallback_client, fallback_model = self.resolve_provider(self.fallback_provider)
                return self.chat(messages, fallback_provider, fallback_client, fallback_model)
            raise self._normalize_error(exc, provider) from exc

    def stream_chat(self, messages: list[dict], provider: str, client: OpenAI, model: str) -> Iterable[str]:
        try:
            response = client.chat.completions.create(
                model=model,
                messages=messages,
                temperature=0.7,
                max_tokens=4096,
                stream=True,
                timeout=self.timeout_seconds,
            )
            for chunk in response:
                if not chunk.choices:
                    continue
                delta = chunk.choices[0].delta
                if delta.content:
                    yield delta.content
        except Exception as exc:
            raise self._normalize_error(exc, provider) from exc

    def supports_vision(self, provider: str, model: str) -> bool:
        return self.supports_multimodal(provider, model, "vision")

    def supports_audio(self, provider: str, model: str) -> bool:
        return self.supports_multimodal(provider, model, "audio")

    def supports_multimodal(self, provider: str, model: str, modality: str) -> bool:
        key = f"{provider}:{model}".lower()
        if modality == "audio":
            if key not in self._audio_support_cache:
                self._audio_support_cache[key] = self._infer_multimodal_support(
                    provider,
                    model,
                    allow_env="LLM_AUDIO_MODELS",
                    deny_env="LLM_TEXT_ONLY_MODELS",
                    markers=AUDIO_MODEL_MARKERS,
                )
            return self._audio_support_cache[key]
        if key not in self._vision_support_cache:
            self._vision_support_cache[key] = self._infer_multimodal_support(
                provider,
                model,
                allow_env="LLM_VISION_MODELS",
                deny_env="LLM_TEXT_ONLY_MODELS",
                markers=VISION_MODEL_MARKERS,
            )
        return self._vision_support_cache[key]

    def describe_image(self, image_url: str, user_text: str = "") -> str:
        provider, client, model = self.resolve_multimodal_fallback("vision")
        prompt = (
            "请识别这张图片，并用中文输出一段客观简洁的图片内容描述。"
            "只描述能从图片中看到的内容，不要替用户或角色回复。"
        )
        if user_text.strip():
            prompt += f"\n用户随图片发送的文字：{user_text.strip()}"
        messages = [
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": prompt},
                    {"type": "image_url", "image_url": {"url": image_url}},
                ],
            }
        ]
        description, _ = self.chat(messages, provider=provider, client=client, model=model)
        return description.strip()

    def describe_audio(self, audio_url: str, user_text: str = "") -> str:
        if not audio_url:
            return ""
        provider, client, model = self.resolve_multimodal_fallback("audio")
        try:
            response = httpx.get(audio_url, timeout=self.timeout_seconds, follow_redirects=True)
            response.raise_for_status()
        except httpx.HTTPError as exc:
            raise LLMGatewayError("AUDIO_DOWNLOAD_FAILED", f"语音文件下载失败: {exc}", provider) from exc

        file_name = os.path.basename(urlparse(audio_url).path) or "voice.m4a"
        mime_type = response.headers.get("content-type", "audio/mp4").split(";", 1)[0]
        audio_file = BytesIO(response.content)
        audio_file.name = file_name
        if "omni" in model.lower():
            audio_format = os.path.splitext(file_name)[1].lstrip(".").lower() or "wav"
            prompt = "请将这段语音准确转写为中文文本。只输出转写内容，不要解释。"
            if user_text.strip() and user_text.strip() != "__VOICE_ATTACHMENT__":
                prompt += f"\n用户附带文字：{user_text.strip()}"
            messages = [{
                "role": "user",
                "content": [
                    {"type": "text", "text": prompt},
                    {
                        "type": "input_audio",
                        "input_audio": {
                            "data": base64.b64encode(response.content).decode("ascii"),
                            "format": audio_format,
                        },
                    },
                ],
            }]
            transcription, _ = self.chat(messages, provider=provider, client=client, model=model)
            return transcription.strip()
        try:
            transcription = client.audio.transcriptions.create(
                model=model,
                file=(file_name, audio_file, mime_type),
                response_format="text",
            )
        except Exception as exc:
            raise self._normalize_error(exc, provider) from exc
        return str(getattr(transcription, "text", transcription)).strip()

    def resolve_audio_fallback(self) -> tuple[str, OpenAI, str]:
        return self.resolve_multimodal_fallback("audio")

    def _describe_image_with_zhipu(self, image_url: str, user_text: str = "") -> str:
        try:
            from zai import ZhipuAiClient
        except ImportError as exc:
            raise LLMGatewayError(
                "VISION_FALLBACK_SDK_MISSING",
                "使用智谱视觉 fallback 需要安装 zai-sdk",
                "zhipu",
            ) from exc

        api_key = os.getenv("LLM_VISION_FALLBACK_API_KEY") or PROVIDERS.get("zhipu", {}).get("api_key")
        if not api_key:
            raise LLMGatewayError("LLM_AUTH_FAILED", "zhipu 未配置 API Key", "zhipu")

        model = os.getenv("LLM_VISION_FALLBACK_MODEL") or "glm-4.6v"
        prompt = (
            "请识别这张图片，并用中文输出一段客观简洁的图片内容描述。"
            "只描述能从图片中看到的内容，不要替用户或角色回复。"
        )
        if user_text.strip():
            prompt += f"\n用户随图片发送的文字：{user_text.strip()}"

        client = ZhipuAiClient(api_key=api_key)
        response = client.chat.completions.create(
            model=model,
            messages=[
                {
                    "role": "user",
                    "content": [
                        {"type": "image_url", "image_url": {"url": image_url}},
                        {"type": "text", "text": prompt},
                    ],
                }
            ],
            thinking={"type": os.getenv("LLM_VISION_FALLBACK_THINKING", "enabled")},
        )
        message = response.choices[0].message
        content = getattr(message, "content", None)
        if isinstance(content, str):
            return content.strip()
        return str(message).strip()

    def resolve_vision_fallback(self) -> tuple[str, OpenAI, str]:
        return self.resolve_multimodal_fallback("vision")

    def resolve_multimodal_fallback(self, modality: str) -> tuple[str, OpenAI, str]:
        """Resolve one shared API configuration for image and audio understanding."""
        if modality not in {"vision", "audio"}:
            raise ValueError(f"unsupported multimodal modality: {modality}")
        legacy_prefix = "VISION" if modality == "vision" else "AUDIO"
        model = (
            os.getenv(f"LLM_MULTIMODAL_{modality.upper()}_MODEL")
            or os.getenv(f"LLM_{legacy_prefix}_FALLBACK_MODEL")
            or None
        )
        provider = (
            os.getenv("LLM_MULTIMODAL_PROVIDER")
            or os.getenv(f"LLM_{legacy_prefix}_FALLBACK_PROVIDER")
            or self.fallback_provider
        )
        api_key = os.getenv("LLM_MULTIMODAL_API_KEY") or os.getenv(f"LLM_{legacy_prefix}_FALLBACK_API_KEY")
        base_url = os.getenv("LLM_MULTIMODAL_BASE_URL") or os.getenv(f"LLM_{legacy_prefix}_FALLBACK_BASE_URL")
        if provider == "qwen":
            api_key = os.getenv("QWEN_API_KEY") or api_key
            base_url = os.getenv("QWEN_BASE_URL") or base_url
        if api_key and base_url:
            return provider or "custom", OpenAI(api_key=api_key, base_url=base_url, timeout=self.timeout_seconds), model or "multimodal-model"
        if not provider:
            raise LLMGatewayError("MULTIMODAL_FALLBACK_NOT_CONFIGURED", "未配置多模态 fallback 模型", None)
        resolved_provider, client, resolved_model = self.resolve_provider(provider, model=model)
        return resolved_provider, client, model or resolved_model

    def embeddings(self, texts: list[str], provider: str, client: OpenAI, model: str = "text-embedding-3-small") -> list[list[float]]:
        try:
            response = client.embeddings.create(model=model, input=texts, timeout=self.timeout_seconds)
            return [item.embedding for item in response.data]
        except Exception as exc:
            raise self._normalize_error(exc, provider) from exc

    def health_check(self, provider: str) -> dict[str, Any]:
        _, client, _ = self.resolve_provider(provider)
        started = perf_counter()
        try:
            client.models.list(timeout=8)
            return {"provider": provider, "status": "ok", "latency_ms": int((perf_counter() - started) * 1000)}
        except Exception as exc:
            err = self._normalize_error(exc, provider)
            return {"provider": provider, "status": err.code, "latency_ms": int((perf_counter() - started) * 1000)}

    def _client(self, provider: str) -> OpenAI:
        cfg = PROVIDERS[provider]
        api_pool_manager.timeout_seconds = self.timeout_seconds
        return api_pool_manager.client_for(provider, cfg)

    def _can_fallback(self, provider: str) -> bool:
        return bool(self.fallback_provider and self.fallback_provider != provider and self.fallback_provider in PROVIDERS)

    @staticmethod
    def _infer_vision_support(provider: str, model: str) -> bool:
        return LLMGateway._infer_multimodal_support(
            provider,
            model,
            allow_env="LLM_VISION_MODELS",
            deny_env="LLM_TEXT_ONLY_MODELS",
            markers=VISION_MODEL_MARKERS,
        )

    @staticmethod
    def _infer_multimodal_support(
        provider: str,
        model: str,
        allow_env: str,
        deny_env: str,
        markers: tuple[str, ...],
    ) -> bool:
        provider_model = f"{provider}:{model}".lower()
        model_name = (model or "").lower()
        allowed_models = _split_env_list(allow_env)
        denied_models = _split_env_list(deny_env)
        if provider_model in allowed_models or model_name in allowed_models:
            return True
        if provider_model in denied_models or model_name in denied_models:
            return False
        return any(marker in model_name for marker in markers)

    @staticmethod
    def _normalize_error(exc: Exception, provider: str | None = None) -> LLMGatewayError:
        if isinstance(exc, (APITimeoutError, TimeoutError)):
            return LLMGatewayError("LLM_TIMEOUT", "模型请求超时", provider)
        if isinstance(exc, AuthenticationError):
            return LLMGatewayError("LLM_AUTH_FAILED", "模型认证失败", provider)
        if isinstance(exc, RateLimitError):
            return LLMGatewayError("LLM_RATE_LIMITED", "模型服务限流", provider)
        if isinstance(exc, APIConnectionError):
            return LLMGatewayError("LLM_CONNECTION_FAILED", "模型服务连接失败", provider)
        if isinstance(exc, APIStatusError):
            return LLMGatewayError("LLM_PROVIDER_ERROR", f"模型服务返回错误: {exc.status_code}", provider)
        if isinstance(exc, LLMGatewayError):
            return exc
        return LLMGatewayError("LLM_FAILED", str(exc), provider)
