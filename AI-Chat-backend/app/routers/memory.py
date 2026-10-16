from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas import MemoryEventCreate, MemoryEventResponse, MemoryEventUpdate
from app.services.memory_event_service import MemoryEventService
from app.utils.auth import get_current_user

router = APIRouter(prefix="/memory", tags=["记忆管理"])


@router.get("/{persona_id}", response_model=list[MemoryEventResponse])
def list_memory_events(
    persona_id: int,
    db: Session = Depends(get_db),
    user_id: int = Depends(get_current_user),
):
    return MemoryEventService(db, user_id).list_events(persona_id)


@router.post("/{persona_id}", response_model=MemoryEventResponse, status_code=201)
def create_memory_event(
    persona_id: int,
    data: MemoryEventCreate,
    db: Session = Depends(get_db),
    user_id: int = Depends(get_current_user),
):
    return MemoryEventService(db, user_id).create_event(persona_id, data)


@router.put("/{event_id}", response_model=MemoryEventResponse)
def update_memory_event(
    event_id: int,
    data: MemoryEventUpdate,
    db: Session = Depends(get_db),
    user_id: int = Depends(get_current_user),
):
    return MemoryEventService(db, user_id).update_event(event_id, data)


@router.delete("/{event_id}", status_code=204)
def delete_memory_event(
    event_id: int,
    db: Session = Depends(get_db),
    user_id: int = Depends(get_current_user),
):
    MemoryEventService(db, user_id).delete_event(event_id)


@router.get("/{persona_id}/summary")
def memory_summary(
    persona_id: int,
    db: Session = Depends(get_db),
    user_id: int = Depends(get_current_user),
):
    return MemoryEventService(db, user_id).summary(persona_id)
