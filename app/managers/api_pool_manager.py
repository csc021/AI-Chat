"""Provider client pool manager for LLM calls."""

from __future__ import annotations

from contextlib import contextmanager
from dataclasses import dataclass
import threading
from typing import Iterator

from openai import OpenAI


@dataclass(frozen=True)
class ApiLease:
    provider: str
    client: OpenAI
    model: str


class ApiPoolManager:
    """Owns reusable provider clients and exposes a lease-style API."""

    def __init__(self, timeout_seconds: float | None = None) -> None:
        self.timeout_seconds = timeout_seconds
        self._clients: dict[str, OpenAI] = {}
        self._lock = threading.Lock()

    def client_for(self, provider: str, cfg: dict[str, str]) -> OpenAI:
        with self._lock:
            if provider not in self._clients:
                self._clients[provider] = OpenAI(
                    api_key=cfg["api_key"],
                    base_url=cfg["base_url"],
                    timeout=self.timeout_seconds,
                )
            return self._clients[provider]

    @contextmanager
    def lease(self, provider: str, cfg: dict[str, str], model: str) -> Iterator[ApiLease]:
        yield ApiLease(provider=provider, client=self.client_for(provider, cfg), model=model)


api_pool_manager = ApiPoolManager()

