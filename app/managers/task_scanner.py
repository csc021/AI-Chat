"""Background scanner manager for scheduled tasks."""

from __future__ import annotations

import threading
import os
import time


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
        from app.services.scheduled_tasks import process_scheduled_task_batch
        from app.database import SessionLocal
        from app.services.active_message import generate_active_messages

        active_interval = max(60, int(os.getenv("ACTIVE_MESSAGE_SCAN_SECONDS", "300")))
        next_active_scan = 0.0

        while not self._stop_event.wait(self._interval):
            try:
                stats = process_scheduled_task_batch(limit=50)
                if stats["processed"] or stats["failed"]:
                    print(
                        f"[task-scanner] processed={stats['processed']}"
                        f" failed={stats['failed']}"
                    )
            except Exception as exc:
                print(f"[task-scanner] error: {exc}")
            if time.monotonic() < next_active_scan:
                continue
            next_active_scan = time.monotonic() + active_interval
            db = SessionLocal()
            try:
                generate_active_messages(db)
            except Exception as exc:
                print(f"[active-message-scanner] error: {exc}")
            finally:
                db.close()


scanner = TaskScanner(interval_seconds=max(1, int(os.getenv("SCHEDULED_TASK_SCAN_SECONDS", "1"))))
