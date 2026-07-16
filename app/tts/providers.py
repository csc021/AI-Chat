"""TTS provider voice catalog."""

from __future__ import annotations

from dataclasses import dataclass

from app.config import TTS_DEFAULT_VOICE


@dataclass(frozen=True)
class VoiceOption:
    id: str
    name: str
    provider_voice: str
    description: str = ""


VOICE_OPTIONS: tuple[VoiceOption, ...] = (
    VoiceOption("alloy", "自然中性", "alloy", "稳定、通用的中性音色"),
    VoiceOption("nova", "明亮女声", "nova", "清晰、轻快的女声"),
    VoiceOption("shimmer", "温柔女声", "shimmer", "柔和、亲近的女声"),
    VoiceOption("echo", "清爽男声", "echo", "年轻、清爽的男声"),
    VoiceOption("onyx", "沉稳男声", "onyx", "低沉、稳重的男声"),
    VoiceOption("fable", "叙事音色", "fable", "更适合讲述和安抚"),
    VoiceOption("longxiaochun", "龙小淳", "longxiaochun", "阿里云自然女声"),
    VoiceOption("longxiaoxia", "龙小夏", "longxiaoxia", "阿里云清亮女声"),
    VoiceOption("longxiaocheng", "龙小诚", "longxiaocheng", "阿里云自然男声"),
    VoiceOption("longxiaobai", "龙小白", "longxiaobai", "阿里云青年男声"),
    VoiceOption("Cherry", "千问女声", "Cherry", "千问 Omni 官方示例音色"),
)


def list_voice_options() -> list[dict[str, str]]:
    return [
        {
            "id": item.id,
            "name": item.name,
            "description": item.description,
        }
        for item in VOICE_OPTIONS
    ]


def resolve_voice_id(requested: str | None) -> VoiceOption:
    value = (requested or TTS_DEFAULT_VOICE or "").strip()
    for option in VOICE_OPTIONS:
        if value in {option.id, option.provider_voice}:
            return option
    for option in VOICE_OPTIONS:
        if option.id == TTS_DEFAULT_VOICE or option.provider_voice == TTS_DEFAULT_VOICE:
            return option
    return VOICE_OPTIONS[0]
