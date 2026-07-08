"""Persistent scheduled task helpers with a background scanner.

Replaces threading.Timer with DB-persisted tasks that survive restarts.
"""

from __future__ import annotations

import threading
from datetime import datetime, timedelta, timezone
from typing import Any

from sqlalchemy.orm import Session

from app.database import SessionLocal
from app.models.models import ActiveMessage, Persona, ScheduledTask


def schedule_active_message(
    user_id: int,
    persona_id: int,
    content: str,
    delay_seconds: int,
) -> int | None:
    """Persist an active-message task so it survives process restarts."""
    db = SessionLocal()
    try:
        task = ScheduledTask(
            user_id=user_id,
            persona_id=persona_id,
            task_type="active_message",
            payload={"content": content, "trigger_type": "delayed"},
            run_at=datetime.now(timezone.utc) + timedelta(seconds=delay_seconds),
            status="pending",
        )
        db.add(task)
        db.commit()
        db.refresh(task)
        return task.id
    finally:
        db.close()


def process_due_tasks(db: Session, limit: int = 100) -> dict[str, int]:
    """Run due tasks. Intended for a scheduler or manual trigger endpoint."""
    now = datetime.now(timezone.utc)
    stats = {"processed": 0, "failed": 0}
    tasks = (
        db.query(ScheduledTask)
        .filter(ScheduledTask.status == "pending", ScheduledTask.run_at <= now)
        .order_by(ScheduledTask.run_at.asc(), ScheduledTask.id.asc())
        .limit(limit)
        .all()
    )
    for task in tasks:
        try:
            _run_task(db, task)
            task.status = "done"
            stats["processed"] += 1
        except Exception:
            task.retry_count += 1
            task.status = "failed" if task.retry_count >= 3 else "pending"
            stats["failed"] += 1
        task.updated_at = now
    if tasks:
        db.commit()
    return stats


def _run_task(db: Session, task: ScheduledTask) -> None:
    if task.task_type != "active_message":
        return
    persona = (
        db.query(Persona)
        .filter(Persona.id == task.persona_id, Persona.user_id == task.user_id)
        .first()
    )
    if not persona:
        return
    payload: dict[str, Any] = task.payload or {}
    content = str(payload.get("content") or "").strip()
    if not content:
        return
    msg = ActiveMessage(
        user_id=task.user_id,
        persona_id=persona.id,
        content=content,
        trigger_type=str(payload.get("trigger_type") or "delayed"),
    )
    db.add(msg)
    db.flush()
    # Push real-time notification via WebSocket if user is connected
    _push_msg_ws(task.user_id, msg.id, persona.id, content,
                 str(payload.get("trigger_type") or "delayed"))


class TaskScanner:
    """Background thread that periodically executes due scheduled tasks."""

    def __init__(self, interval_seconds: int = 15) -> None:
        self._interval = interval_seconds
        self._thread: threading.Thread | None = None
        self._stop_event = threading.Event()

    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._stop_event.clear()
        self._thread = threading.Thread(target=self._run, daemon=True, name="task-scanner")
        self._thread.start()

    def stop(self) -> None:
        self._stop_event.set()
        if self._thread:
            self._thread.join(timeout=5)

    def _run(self) -> None:
        while not self._stop_event.wait(self._interval):
            try:
                db = SessionLocal()
                try:
                    stats = process_due_tasks(db, limit=50)
                    if stats["processed"] or stats["failed"]:
                        print(
                            f"[task-scanner] processed={stats['processed']}"
                            f" failed={stats['failed']}"
                        )
                finally:
                    db.close()
            except Exception as exc:
                print(f"[task-scanner] error: {exc}")


scanner = TaskScanner(interval_seconds=15)


def _push_msg_ws(user_id: int, msg_id: int, persona_id: int,
                  content: str, trigger_type: str) -> None:
    """Push active message to connected WebSocket clients (fire-and-forget)."""
    from app.services.connection_manager import push_active_message_nowait

    push_active_message_nowait(user_id, msg_id, persona_id, content, trigger_type)
