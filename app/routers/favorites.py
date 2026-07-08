from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.models import ChatSession, Favorite, Message
from app.schemas import FavoriteCreate, FavoriteResponse
from app.utils.auth import get_current_user

router = APIRouter(prefix="/favorites", tags=["收藏"])


def _to_response(item: Favorite) -> FavoriteResponse:
    return FavoriteResponse(
        id=item.id,
        chat_id=item.chat_id,
        message_id=item.message_id,
        content_preview=item.content_preview,
        role=item.role,
        persona_name=item.persona_name,
        created_at=item.created_at.isoformat(),
    )


@router.post("", response_model=FavoriteResponse, status_code=201)
def create_favorite(
    data: FavoriteCreate,
    db: Session = Depends(get_db),
    user_id: int = Depends(get_current_user),
):
    chat_id = data.chat_id
    role = data.role
    content = data.content_preview.strip()
    if data.message_id:
        message = db.query(Message).filter(Message.id == data.message_id).first()
        if not message:
            raise HTTPException(404, "消息不存在")
        session = db.query(ChatSession).filter(
            ChatSession.id == message.session_id,
            ChatSession.user_id == user_id,
        ).first()
        if not session:
            raise HTTPException(403, "无权收藏该消息")
        chat_id = session.id
        role = message.role
        content = content or message.content[:200]
    elif chat_id:
        session = db.query(ChatSession).filter(
            ChatSession.id == chat_id,
            ChatSession.user_id == user_id,
        ).first()
        if not session:
            raise HTTPException(403, "无权访问该会话")

    if not content:
        raise HTTPException(400, "收藏内容不能为空")

    favorite = Favorite(
        user_id=user_id,
        chat_id=chat_id,
        message_id=data.message_id,
        content_preview=content[:500],
        role=role,
        persona_name=data.persona_name,
    )
    db.add(favorite)
    db.commit()
    db.refresh(favorite)
    return _to_response(favorite)


@router.get("", response_model=list[FavoriteResponse])
def list_favorites(
    page: int = Query(1, ge=1),
    size: int = Query(30, ge=1, le=100),
    db: Session = Depends(get_db),
    user_id: int = Depends(get_current_user),
):
    items = (
        db.query(Favorite)
        .filter(Favorite.user_id == user_id)
        .order_by(Favorite.created_at.desc())
        .offset((page - 1) * size)
        .limit(size)
        .all()
    )
    return [_to_response(item) for item in items]


@router.get("/search", response_model=list[FavoriteResponse])
def search_favorites(
    keyword: str = Query(..., min_length=1),
    db: Session = Depends(get_db),
    user_id: int = Depends(get_current_user),
):
    items = (
        db.query(Favorite)
        .filter(Favorite.user_id == user_id, Favorite.content_preview.contains(keyword))
        .order_by(Favorite.created_at.desc())
        .limit(100)
        .all()
    )
    return [_to_response(item) for item in items]


@router.delete("/{favorite_id}", status_code=204)
def delete_favorite(
    favorite_id: int,
    db: Session = Depends(get_db),
    user_id: int = Depends(get_current_user),
):
    favorite = db.query(Favorite).filter(
        Favorite.id == favorite_id,
        Favorite.user_id == user_id,
    ).first()
    if not favorite:
        raise HTTPException(404, "收藏不存在")
    db.delete(favorite)
    db.commit()

