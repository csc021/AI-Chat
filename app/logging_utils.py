"""Application logging helpers."""

from __future__ import annotations

import logging
import time
import uuid
from contextvars import ContextVar
from logging.handlers import RotatingFileHandler
from pathlib import Path


request_id_var: ContextVar[str] = ContextVar("request_id", default="-")


class RequestIdFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        if not hasattr(record, "request_id"):
            record.request_id = request_id_var.get()
        return True


def new_request_id() -> str:
    return uuid.uuid4().hex[:12]


def set_request_id(request_id: str) -> None:
    request_id_var.set(request_id or "-")


def get_request_id() -> str:
    return request_id_var.get()


def epoch_ms() -> int:
    return int(time.time() * 1000)


def elapsed_ms(started: float) -> int:
    return int((time.perf_counter() - started) * 1000)


def configure_logging() -> None:
    log_dir = Path(__file__).resolve().parents[1] / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)

    formatter = logging.Formatter(
        "%(asctime)s %(levelname)s [%(name)s] [request_id=%(request_id)s] %(message)s"
    )
    request_filter = RequestIdFilter()

    root = logging.getLogger()
    root.setLevel(logging.INFO)
    existing_names = {getattr(handler, "name", "") for handler in root.handlers}

    if "jing_error_file" not in existing_names:
        error_handler = RotatingFileHandler(
            log_dir / "error.log",
            maxBytes=5 * 1024 * 1024,
            backupCount=5,
            encoding="utf-8",
        )
        error_handler.name = "jing_error_file"
        error_handler.setLevel(logging.ERROR)
        error_handler.setFormatter(formatter)
        error_handler.addFilter(request_filter)
        root.addHandler(error_handler)

    if "jing_app_file" not in existing_names:
        app_handler = RotatingFileHandler(
            log_dir / "app.log",
            maxBytes=10 * 1024 * 1024,
            backupCount=5,
            encoding="utf-8",
        )
        app_handler.name = "jing_app_file"
        app_handler.setLevel(logging.INFO)
        app_handler.setFormatter(formatter)
        app_handler.addFilter(request_filter)
        root.addHandler(app_handler)

    for handler in root.handlers:
        handler.addFilter(request_filter)
