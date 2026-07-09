"""LLM request logging for chat jobs."""

from __future__ import annotations

from sqlalchemy.orm import Session

from app.models.models import LlmRequestLog
from app.chat.types import PreparedChat


def log_llm_request(
    db: Session,
    user_id: int,
    prepared: PreparedChat,
    status: str,
    latency_ms: int,
    prompt_tokens: int | None = None,
    completion_tokens: int | None = None,
) -> None:
    try:
        db.add(
            LlmRequestLog(
                user_id=user_id,
                provider=prepared.provider,
                model=prepared.model,
                prompt_tokens=prompt_tokens,
                completion_tokens=completion_tokens,
                latency_ms=latency_ms,
                status=status,
            )
        )
        db.commit()
    except Exception:
        db.rollback()

