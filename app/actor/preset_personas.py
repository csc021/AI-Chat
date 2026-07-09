"""Preset persona service backed by split actor definitions."""

from __future__ import annotations

from copy import deepcopy

from app.actor import PRESET_PERSONAS


def get_all_presets() -> list[dict]:
    """Return preset summaries without full persona_data."""
    return [
        {
            "id": preset["id"],
            "name": preset["name"],
            "avatar_label": preset["avatar_label"],
            "description": preset["description"],
            "tags": preset["tags"],
        }
        for preset in PRESET_PERSONAS
    ]


def get_preset(preset_id: str) -> dict | None:
    """Return a complete preset persona by id."""
    for preset in PRESET_PERSONAS:
        if preset["id"] == preset_id:
            return deepcopy(preset)
    return None
