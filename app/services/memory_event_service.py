from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.models.models import MemoryEmbedding, MemoryEvent, Persona
from app.schemas import MemoryEventCreate, MemoryEventResponse, MemoryEventUpdate
from app.services.memory_service import MemoryService


class MemoryEventService:
    def __init__(self, db: Session, user_id: int):
        self.db = db
        self.user_id = user_id

    def list_events(self, persona_id: int) -> list[MemoryEventResponse]:
        self._ensure_persona(persona_id)
        items = (
            self.db.query(MemoryEvent)
            .filter(MemoryEvent.user_id == self.user_id, MemoryEvent.persona_id == persona_id)
            .order_by(MemoryEvent.importance.desc(), MemoryEvent.created_at.desc())
            .all()
        )
        return [self._to_response(item) for item in items]

    def create_event(self, persona_id: int, data: MemoryEventCreate) -> MemoryEventResponse:
        self._ensure_persona(persona_id)
        title = data.title.strip()
        if not title:
            raise HTTPException(400, "记忆标题不能为空")
        item = MemoryEvent(
            user_id=self.user_id,
            persona_id=persona_id,
            event_type=data.event_type,
            title=title,
            description=data.description,
            event_time=data.event_time,
            importance=self._clamp_importance(data.importance),
        )
        self.db.add(item)
        self.db.commit()
        self.db.refresh(item)
        MemoryService(self.db).index_event(item)
        return self._to_response(item)

    def update_event(self, event_id: int, data: MemoryEventUpdate) -> MemoryEventResponse:
        item = self._get_owned_event(event_id)
        for field in ["event_type", "title", "description", "event_time", "importance", "confirmed"]:
            value = getattr(data, field)
            if value is None:
                continue
            if field == "importance":
                value = self._clamp_importance(value)
            if field == "title":
                value = value.strip()
                if not value:
                    raise HTTPException(400, "记忆标题不能为空")
            setattr(item, field, value)
        self.db.commit()
        self.db.refresh(item)
        if item.confirmed:
            MemoryService(self.db).index_event(item)
        return self._to_response(item)

    def delete_event(self, event_id: int) -> None:
        item = self._get_owned_event(event_id)
        self.db.query(MemoryEmbedding).filter(
            MemoryEmbedding.memory_event_id == event_id,
            MemoryEmbedding.user_id == self.user_id,
        ).delete(synchronize_session=False)
        self.db.delete(item)
        self.db.commit()

    def summary(self, persona_id: int) -> dict:
        self._ensure_persona(persona_id)
        events = (
            self.db.query(MemoryEvent)
            .filter(MemoryEvent.user_id == self.user_id, MemoryEvent.persona_id == persona_id)
            .order_by(MemoryEvent.importance.desc(), MemoryEvent.created_at.desc())
            .limit(20)
            .all()
        )
        return {"summary": "\n".join(f"- {e.title}: {e.description or ''}".strip() for e in events)}

    def _ensure_persona(self, persona_id: int) -> Persona:
        persona = self.db.query(Persona).filter(
            Persona.id == persona_id,
            Persona.user_id == self.user_id,
        ).first()
        if not persona:
            raise HTTPException(404, "角色不存在")
        return persona

    def _get_owned_event(self, event_id: int) -> MemoryEvent:
        item = self.db.query(MemoryEvent).filter(
            MemoryEvent.id == event_id,
            MemoryEvent.user_id == self.user_id,
        ).first()
        if not item:
            raise HTTPException(404, "记忆事件不存在")
        return item

    def _to_response(self, item: MemoryEvent) -> MemoryEventResponse:
        return MemoryEventResponse(
            id=item.id,
            persona_id=item.persona_id,
            event_type=item.event_type,
            title=item.title,
            description=item.description,
            event_time=item.event_time.isoformat() if item.event_time else None,
            importance=item.importance,
            ai_generated=item.ai_generated,
            confirmed=item.confirmed,
            created_at=item.created_at.isoformat(),
            updated_at=item.updated_at.isoformat(),
        )

    @staticmethod
    def _clamp_importance(value: int) -> int:
        return max(1, min(5, value))
