"""Background scanner manager for scheduled tasks."""

from __future__ import annotations

import threading
import os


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


scanner = TaskScanner(interval_seconds=max(1, int(os.getenv("SCHEDULED_TASK_SCAN_SECONDS", "1"))))
