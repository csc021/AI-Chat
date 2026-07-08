"""Conversation summary extension point."""

from __future__ import annotations

from sqlalchemy.orm import Session

from app.models.models import ConversationSummary, Message


class ConversationSummaryService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def save_summary(
        self,
        session_id: int,
        summary: str,
        message_from_id: int | None = None,
        message_to_id: int | None = None,
    ) -> ConversationSummary:
        item = ConversationSummary(
            session_id=session_id,
            summary=summary,
            message_from_id=message_from_id,
            message_to_id=message_to_id,
        )
        self.db.add(item)
        self.db.commit()
        self.db.refresh(item)
        return item

    def latest_summary_text(self, session_id: int) -> str:
        item = (
            self.db.query(ConversationSummary)
            .filter(ConversationSummary.session_id == session_id)
            .order_by(ConversationSummary.created_at.desc(), ConversationSummary.id.desc())
            .first()
        )
        return item.summary if item else ""

    def message_window_needs_summary(self, session_id: int, threshold: int = 80) -> bool:
        count = self.db.query(Message).filter(Message.session_id == session_id).count()
        return count >= threshold

    def refresh_summary(self, session_id: int, window: int = 60) -> ConversationSummary | None:
        messages = (
            self.db.query(Message)
            .filter(Message.session_id == session_id)
            .order_by(Message.created_at.desc(), Message.id.desc())
            .limit(window)
            .all()
        )
        if not messages:
            return None
        ordered = list(reversed(messages))
        first = ordered[0]
        last = ordered[-1]
        lines = []
        for item in ordered:
            role = "用户" if item.role == "user" else "角色"
            text = (item.content or "").replace("\n", " ").strip()
            if text:
                lines.append(f"{role}: {text[:120]}")
        return self.save_summary(
            session_id=session_id,
            summary="\n".join(lines[-30:]),
            message_from_id=first.id,
            message_to_id=last.id,
        )
