from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.models import ActiveMessage, Persona
from app.schemas import ActiveMessageResponse
from app.utils.auth import get_current_user

router = APIRouter(prefix="/messages", tags=["主动消息"])


@router.get("/pending", response_model=list[ActiveMessageResponse])
def pending_messages(
    db: Session = Depends(get_db),
    user_id: int = Depends(get_current_user),
):
    """获取当前用户的所有未读主动消息"""
    items = (
        db.query(ActiveMessage)
        .filter(ActiveMessage.user_id == user_id, ActiveMessage.is_read == False)
        .order_by(ActiveMessage.created_at.asc())
        .limit(50)
        .all()
    )
    return [
        ActiveMessageResponse(
            id=item.id,
            persona_id=item.persona_id,
            content=item.content,
            trigger_type=item.trigger_type,
            created_at=item.created_at.isoformat(),
        )
        for item in items
    ]


@router.get("/pending/count")
def pending_count(
    db: Session = Depends(get_db),
    user_id: int = Depends(get_current_user),
):
    """获取未读主动消息数量"""
    count = (
        db.query(ActiveMessage)
        .filter(ActiveMessage.user_id == user_id, ActiveMessage.is_read == False)
        .count()
    )
    return {"count": count}


@router.post("/{message_id}/read")
def mark_message_read(
    message_id: int,
    db: Session = Depends(get_db),
    user_id: int = Depends(get_current_user),
):
    """标记一条主动消息为已读"""
    item = db.query(ActiveMessage).filter(
        ActiveMessage.id == message_id,
        ActiveMessage.user_id == user_id,
    ).first()
    if not item:
        raise HTTPException(404, "主动消息不存在")
    item.is_read = True
    db.commit()
    return {"message": "已读"}


@router.post("/read-all")
def mark_all_read(
    db: Session = Depends(get_db),
    user_id: int = Depends(get_current_user),
):
    """标记所有主动消息为已读"""
    db.query(ActiveMessage).filter(
        ActiveMessage.user_id == user_id,
        ActiveMessage.is_read == False,
    ).update({"is_read": True})
    db.commit()
    return {"message": "已全部标为已读"}


@router.post("/trigger")
def trigger_active_messages(
    db: Session = Depends(get_db),
):
    """
    触发主动消息生成（供定时任务或手动调用）。
    扫描所有用户:
      1. 到期约定提醒 → 生成提醒消息
      2. 恋人关系角色 → 按概率生成问候消息
    """
    from app.services.active_message import generate_active_messages
    from app.services.scheduled_tasks import process_due_tasks

    task_stats = process_due_tasks(db)
    stats = generate_active_messages(db)
    return {"status": "ok", "scheduled_tasks": task_stats, "stats": stats}
