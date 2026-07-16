"""Capability routing for media analysis before chat generation."""

from __future__ import annotations

from dataclasses import dataclass
import os
from typing import Protocol

from app.infra.chat_media import MediaAsset
from app.llm.gateway import LLMGateway
from app.services.ai_gateway import SpeechGateway, VideoGateway, VisionGateway


@dataclass(frozen=True)
class CapabilitySelection:
    capability: str
    provider: str | None
    model: str | None
    empty_error_code: str


class MediaCapability(Protocol):
    def selection(self) -> CapabilitySelection:
        ...

    def analyze(self, asset: MediaAsset, user_text: str) -> str:
        ...


class VisionGatewayProtocol(Protocol):
    def analyze_image(self, asset: MediaAsset, user_text: str) -> str:
        ...


class SpeechGatewayProtocol(Protocol):
    def transcribe(self, asset: MediaAsset, user_text: str) -> str:
        ...


class VideoGatewayProtocol(Protocol):
    def analyze_video(self, asset: MediaAsset, user_text: str) -> str:
        ...


class VisionService:
    def __init__(self, vision_gateway: VisionGatewayProtocol) -> None:
        self.vision_gateway = vision_gateway

    def selection(self) -> CapabilitySelection:
        return CapabilitySelection(
            capability="vision",
            provider=os.getenv("LLM_MULTIMODAL_PROVIDER") or os.getenv("LLM_VISION_FALLBACK_PROVIDER"),
            model=os.getenv("LLM_MULTIMODAL_VISION_MODEL") or os.getenv("LLM_VISION_FALLBACK_MODEL"),
            empty_error_code="VISION_FAILED",
        )

    def analyze(self, asset: MediaAsset, user_text: str) -> str:
        return self.vision_gateway.analyze_image(asset, user_text)


class VoiceService:
    def __init__(self, speech_gateway: SpeechGatewayProtocol) -> None:
        self.speech_gateway = speech_gateway

    def selection(self) -> CapabilitySelection:
        return CapabilitySelection(
            capability="voice",
            provider=os.getenv("ASR_PROVIDER") or os.getenv("LLM_MULTIMODAL_PROVIDER") or os.getenv("LLM_AUDIO_FALLBACK_PROVIDER"),
            model=os.getenv("ASR_MODEL") or os.getenv("LLM_MULTIMODAL_AUDIO_MODEL") or os.getenv("LLM_AUDIO_FALLBACK_MODEL"),
            empty_error_code="AUDIO_TRANSCRIPTION_FAILED",
        )

    def analyze(self, asset: MediaAsset, user_text: str) -> str:
        return self.speech_gateway.transcribe(asset, user_text)


class VideoService:
    def __init__(self, video_gateway: VideoGatewayProtocol) -> None:
        self.video_gateway = video_gateway

    def selection(self) -> CapabilitySelection:
        return CapabilitySelection(
            capability="video",
            provider=os.getenv("LLM_MULTIMODAL_PROVIDER") or os.getenv("LLM_VISION_FALLBACK_PROVIDER"),
            model=(
                os.getenv("LLM_MULTIMODAL_VIDEO_MODEL")
                or os.getenv("LLM_MULTIMODAL_VISION_MODEL")
                or os.getenv("LLM_VISION_FALLBACK_MODEL")
            ),
            empty_error_code="VIDEO_ANALYSIS_FAILED",
        )

    def analyze(self, asset: MediaAsset, user_text: str) -> str:
        return self.video_gateway.analyze_video(asset, user_text)


class CapabilityRouter:
    """Route parsed message media to the capability service that owns it."""

    def __init__(
        self,
        llm_gateway: LLMGateway,
        vision_gateway: VisionGatewayProtocol | None = None,
        speech_gateway: SpeechGatewayProtocol | None = None,
        video_gateway: VideoGatewayProtocol | None = None,
    ) -> None:
        vision_gateway = vision_gateway or VisionGateway(llm_gateway)
        speech_gateway = speech_gateway or SpeechGateway(llm_gateway)
        video_gateway = video_gateway or VideoGateway(llm_gateway)
        self._services: dict[str, MediaCapability] = {
            "image": VisionService(vision_gateway),
            "voice": VoiceService(speech_gateway),
            "video": VideoService(video_gateway),
        }

    def supports(self, message_type: str) -> bool:
        return message_type in self._services

    def selection_for(self, message_type: str) -> CapabilitySelection:
        return self._service_for(message_type).selection()

    def analyze_media(self, message_type: str, asset: MediaAsset, user_text: str) -> str:
        return self._service_for(message_type).analyze(asset, user_text)

    def _service_for(self, message_type: str) -> MediaCapability:
        service = self._services.get(message_type)
        if service is None:
            raise ValueError(f"unsupported capability message type: {message_type}")
        return service
