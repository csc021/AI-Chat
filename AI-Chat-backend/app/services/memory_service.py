"""Long-term memory service.

The first implementation stores embedding records as JSON-compatible payloads.
It keeps the service boundary stable so pgvector or Qdrant can be introduced
without changing routers or chat orchestration.
"""

from __future__ import annotations

import hashlib
import math

from sqlalchemy.orm import Session

from app.models.models import MemoryEmbedding, MemoryEvent


class MemoryEmbeddingService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def index_event(self, event: MemoryEvent, embedding: list[float] | None = None) -> MemoryEmbedding:
        content = f"{event.title}: {event.description or ''}".strip()
        vector = embedding or self.embed_text(content)
        existing = (
            self.db.query(MemoryEmbedding)
            .filter(MemoryEmbedding.memory_event_id == event.id)
            .first()
        )
        if existing:
            existing.content = content
            existing.embedding = vector
            existing.importance = event.importance
            self.db.commit()
            self.db.refresh(existing)
            return existing
        item = MemoryEmbedding(
            user_id=event.user_id,
            persona_id=event.persona_id,
            memory_event_id=event.id,
            content=content,
            embedding=vector,
            importance=event.importance,
        )
        self.db.add(item)
        self.db.commit()
        self.db.refresh(item)
        return item

    def recall_text(self, user_id: int, persona_id: int, query: str, limit: int = 8) -> str:
        items = (
            self.db.query(MemoryEmbedding)
            .filter(MemoryEmbedding.user_id == user_id, MemoryEmbedding.persona_id == persona_id)
            .all()
        )
        if not items:
            return ""
        query_vec = self.embed_text(query)
        ranked = sorted(
            items,
            key=lambda item: (
                self.cosine_similarity(query_vec, item.embedding or []),
                item.importance or 0,
            ),
            reverse=True,
        )
        return "\n".join(f"- {item.content}" for item in ranked[:limit])

    def recent_memory_text(self, user_id: int, persona_id: int, limit: int = 20) -> str:
        items = (
            self.db.query(MemoryEmbedding)
            .filter(MemoryEmbedding.user_id == user_id, MemoryEmbedding.persona_id == persona_id)
            .order_by(MemoryEmbedding.importance.desc(), MemoryEmbedding.created_at.desc())
            .limit(limit)
            .all()
        )
        if not items:
            return ""
        return "\n".join(f"- {item.content}" for item in items)

    @staticmethod
    def embed_text(text: str, dimensions: int = 64) -> list[float]:
        vector = [0.0] * dimensions
        tokens = [part for part in text.lower().replace("\n", " ").split(" ") if part]
        if not tokens:
            tokens = list(text.lower())
        for token in tokens:
            digest = hashlib.sha256(token.encode("utf-8")).digest()
            index = int.from_bytes(digest[:4], "big") % dimensions
            sign = 1.0 if digest[4] % 2 == 0 else -1.0
            vector[index] += sign
        norm = math.sqrt(sum(value * value for value in vector))
        if norm == 0:
            return vector
        return [value / norm for value in vector]

    @staticmethod
    def cosine_similarity(left: list[float], right: list[float]) -> float:
        if not left or not right:
            return 0.0
        size = min(len(left), len(right))
        return sum(left[i] * right[i] for i in range(size))


MemoryService = MemoryEmbeddingService
