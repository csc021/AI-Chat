"""Context objects produced by capability results before prompt building."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class MediaContext:
    image_summary: str | None = None
    audio_summary: str | None = None
    video_summary: str | None = None

    def as_prompt_parts(self) -> tuple[str | None, str | None, str | None]:
        return self.image_summary, self.audio_summary, self.video_summary


class ContextBuilder:
    def media_context(self, message_type: str, analysis: str | None) -> MediaContext:
        clean_analysis = (analysis or "").strip() or None
        if message_type == "image":
            return MediaContext(image_summary=clean_analysis)
        if message_type == "voice":
            return MediaContext(audio_summary=clean_analysis)
        if message_type == "video":
            return MediaContext(video_summary=clean_analysis)
        return MediaContext()
