# 角色路由 — 创建 / 列表 / 详情 / 删除

from fastapi import APIRouter, Depends, UploadFile, File, Form
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas import PersonaCreate, PersonaResponse
from app.services.persona_service import PersonaService
from app.actor.preset_personas import get_all_presets
from app.utils.auth import get_current_user

router = APIRouter(prefix="/personas", tags=["角色"])


@router.get("/presets")
def list_presets():
    """获取所有预设角色列表（摘要）"""
    return get_all_presets()


@router.post("/presets/{preset_id}", response_model=PersonaResponse, status_code=201)
async def create_from_preset(
    preset_id: str,
    name: str | None = Form(None),
    gender: str | None = Form(None),
    personality: str | None = Form(None),
    avatar_file: UploadFile | None = File(None),
    db: Session = Depends(get_db),
    user_id: int = Depends(get_current_user),
):
    """从预设角色创建 Persona（支持自定义名称、头像、性别和性格）"""
    avatar_content = await avatar_file.read() if avatar_file and avatar_file.filename else None
    return PersonaService(db, user_id).create_from_preset(
        preset_id=preset_id,
        name=name,
        gender=gender,
        personality=personality,
        avatar_content=avatar_content,
        avatar_filename=avatar_file.filename if avatar_file else None,
    )


@router.post("/", response_model=PersonaResponse, status_code=201)
def create_persona(
    data: PersonaCreate,
    db: Session = Depends(get_db),
    user_id: int = Depends(get_current_user),
):
    """上传聊天记录，LLM 分析五层人格，创建 AI 角色"""
    return PersonaService(db, user_id).create_persona(data)


@router.get("/", response_model=list[PersonaResponse])
def list_personas(
    db: Session = Depends(get_db),
    user_id: int = Depends(get_current_user),
):
    """获取当前用户的所有角色"""
    return PersonaService(db, user_id).list_personas()


@router.get("/{persona_id}", response_model=PersonaResponse)
def get_persona(
    persona_id: int,
    db: Session = Depends(get_db),
    user_id: int = Depends(get_current_user),
):
    """获取单个角色详情"""
    return PersonaService(db, user_id).get_persona(persona_id)


@router.put("/{persona_id}", response_model=PersonaResponse)
async def update_persona(
    persona_id: int,
    name: str | None = Form(None),
    avatar_file: UploadFile | None = File(None),
    db: Session = Depends(get_db),
    user_id: int = Depends(get_current_user),
):
    """更新角色名称和头像"""
    avatar_content = await avatar_file.read() if avatar_file and avatar_file.filename else None
    return PersonaService(db, user_id).update_persona(
        persona_id=persona_id,
        name=name,
        avatar_content=avatar_content,
        avatar_filename=avatar_file.filename if avatar_file else None,
    )


@router.post("/upload", response_model=PersonaResponse, status_code=201)
async def upload_persona(
    name: str = Form(...),
    file: UploadFile = File(...),
    avatar: str | None = Form(None),
    avatar_file: UploadFile | None = File(None),
    consent_agreed: bool = Form(False),
    db: Session = Depends(get_db),
    user_id: int = Depends(get_current_user),
):
    """上传聊天记录文件（TXT/HTML），自动解析文本并分析人格"""
    content = await file.read()
    avatar_content = await avatar_file.read() if avatar_file and avatar_file.filename else None
    return PersonaService(db, user_id).upload_persona(
        name=name,
        content=content,
        filename=file.filename or "",
        avatar=avatar,
        consent_agreed=consent_agreed,
        avatar_content=avatar_content,
        avatar_filename=avatar_file.filename if avatar_file else None,
    )


@router.delete("/{persona_id}", status_code=204)
def delete_persona(
    persona_id: int,
    db: Session = Depends(get_db),
    user_id: int = Depends(get_current_user),
):
    """删除角色（级联删除关联的聊天消息、会话）"""
    PersonaService(db, user_id).delete_persona(persona_id)
