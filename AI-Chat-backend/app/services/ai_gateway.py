"""AI gateway boundaries for non-text capabilities."""

from __future__ import annotations

from app.infra.chat_media import MediaAsset
from app.llm.gateway import LLMGateway


class VisionGateway:
    def __init__(self, llm_gateway: LLMGateway) -> None:
        self.llm_gateway = llm_gateway

    def analyze_image(self, asset: MediaAsset, user_text: str) -> str:
        return self.llm_gateway.describe_image(asset, user_text)


class SpeechGateway:
    def __init__(self, llm_gateway: LLMGateway) -> None:
        self.llm_gateway = llm_gateway

    def transcribe(self, asset: MediaAsset, user_text: str) -> str:
        return self.llm_gateway.describe_audio(asset, user_text)


class VideoGateway:
    def __init__(self, llm_gateway: LLMGateway) -> None:
        self.llm_gateway = llm_gateway

    def analyze_video(self, asset: MediaAsset, user_text: str) -> str:
        return self.llm_gateway.describe_video(asset, user_text)
