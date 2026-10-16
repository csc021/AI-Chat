"""Legacy scheduled task helpers.

Scans the scheduled_tasks table every 15 seconds and executes due tasks.
Survives process restarts; safe for single-instance deployments.
"""

from __future__ import annotations

from datetime import datetime, timezone

from app.managers.task_scanner import scanner as task_scanner
from app.database import SessionLocal
from app.models.models import ActiveMessage, Persona, ScheduledTask


def schedule_delayed_message(
    user_id: int, persona_id: int, content: str, delay_seconds: int
) -> None:
    """Persist a delayed message task to the database."""
    db = SessionLocal()
    try:
        run_at = datetime.now(timezone.utc).timestamp() + delay_seconds
        task = ScheduledTask(
            user_id=user_id,
            persona_id=persona_id,
            task_type="delayed_message",
            payload={"content": content, "delay_seconds": delay_seconds},
            run_at=datetime.fromtimestamp(run_at, tz=timezone.utc),
            status="pending",
        )
        db.add(task)
        db.commit()
    finally:
        db.close()


def _process_delayed_message(db, task: ScheduledTask) -> bool:
    """Execute a single delayed message task. Returns True on success."""
    payload = task.payload or {}
    content = payload.get("content", "")
    if not content or not task.persona_id:
        task.status = "failed"
        return False

    persona = db.query(Persona).filter(Persona.id == task.persona_id).first()
    if not persona:
        task.status = "failed"
        return False

    db.add(
        ActiveMessage(
            user_id=task.user_id,
            persona_id=task.persona_id,
            content=content,
            trigger_type="delayed",
        )
    )
    task.status = "done"
    return True


def _process_due_tasks() -> dict:
    """Scan and execute all due pending tasks. Returns stats dict."""
    db = SessionLocal()
    stats = {"processed": 0, "failed": 0}
    try:
        now = datetime.now(timezone.utc)
        due_tasks = (
            db.query(ScheduledTask)
            .filter(
                ScheduledTask.status == "pending",
                ScheduledTask.run_at <= now,
            )
            .order_by(ScheduledTask.run_at)
            .limit(50)
            .all()
        )
        for task in due_tasks:
            try:
                success = _process_delayed_message(db, task)
                if success:
                    stats["processed"] += 1
                else:
                    stats["failed"] += 1
                    task.retry_count = (task.retry_count or 0) + 1
            except Exception:
                stats["failed"] += 1
                task.retry_count = (task.retry_count or 0) + 1
        db.commit()
    finally:
        db.close()
    return stats

