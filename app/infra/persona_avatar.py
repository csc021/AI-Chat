"""Avatar storage helpers for personas."""

from __future__ import annotations

import os
import uuid
from pathlib import Path

from fastapi import HTTPException


MAX_AVATAR_SIZE = 5 * 1024 * 1024
AVATAR_DIR = Path(__file__).resolve().parent.parent.parent / "static" / "avatars"
AVATAR_DIR.mkdir(parents=True, exist_ok=True)


def save_avatar(content: bytes | None, filename: str | None) -> str | None:
    if not content:
        return None
    if len(content) > MAX_AVATAR_SIZE:
        raise HTTPException(status_code=413, detail="头像文件过大，最大支持 5MB")
    ext = os.path.splitext(filename or "avatar.jpg")[1] or ".jpg"
    avatar_filename = f"persona_{uuid.uuid4().hex}{ext}"
    avatar_filepath = AVATAR_DIR / avatar_filename
    with open(avatar_filepath, "wb") as file:
        file.write(content)
    return f"/static/avatars/{avatar_filename}"
