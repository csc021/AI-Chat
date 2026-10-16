# 数据库模型定义

from sqlalchemy import Boolean, Column, Integer, String, Text, DateTime, ForeignKey, JSON, Index, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import relationship
from datetime import datetime, timezone
from app.database import Base

JsonType = JSON().with_variant(JSONB, "postgresql")


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, autoincrement=True)
    phone = Column(String(20), unique=True, nullable=True, comment="手机号")
    email = Column(String(100), unique=True, nullable=True, comment="邮箱")
    password_hash = Column(String(255), nullable=False, comment="密码哈希")
    nickname = Column(String(50), nullable=False, comment="昵称")
    avatar = Column(String(500), nullable=True, comment="头像URL")
    balance = Column(Integer, default=0, comment="账户余额（点数）")
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))

    personas = relationship("Persona", back_populates="user")


class Persona(Base):
    __tablename__ = "personas"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    name = Column(String(50), nullable=False, comment="角色名称")
    avatar = Column(String(500), nullable=True)
    persona_data = Column(JsonType, nullable=True, comment="五层人格数据")
    source_text = Column(Text, nullable=True, comment="原始聊天记录摘要")
    source_type = Column(String(20), default="uploaded", comment="preset 或 uploaded")
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))

    user = relationship("User", back_populates="personas")
    sessions = relationship("ChatSession", back_populates="persona")


class ChatSession(Base):
    __tablename__ = "chat_sessions"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    persona_id = Column(Integer, ForeignKey("personas.id"), nullable=False)
    title = Column(String(100), nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))

    persona = relationship("Persona", back_populates="sessions")
    messages = relationship("Message", back_populates="session")


class Message(Base):
    __tablename__ = "messages"
    __table_args__ = (
        Index(
            "uq_messages_user_client_message",
            "user_id",
            "client_message_id",
            unique=True,
            postgresql_where=text("role = 'user' AND client_message_id IS NOT NULL"),
        ),
        Index(
            "ix_messages_queue_recovery",
            "status",
            "queue_id",
            "updated_at",
            postgresql_where=text("role = 'user'"),
        ),
    )

    id = Column(Integer, primary_key=True, autoincrement=True)
    session_id = Column(Integer, ForeignKey("chat_sessions.id"), nullable=False)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    role = Column(String(10), nullable=False, comment="user 或 ai")
    content = Column(Text, nullable=False)
    message_type = Column(String(20), nullable=False, default="text", comment="text 或 image")
    media_url = Column(String(500), nullable=True)
    client_message_id = Column(String(64), nullable=True, comment="客户端消息ID，用于重连防重")
    request_id = Column(String(64), nullable=True, index=True)
    request_fingerprint = Column(String(64), nullable=True)
    queue_id = Column(String(64), nullable=True)
    result_message_id = Column(Integer, ForeignKey("messages.id", ondelete="SET NULL"), nullable=True)
    error_code = Column(String(64), nullable=True)
    error_message = Column(Text, nullable=True)
    provider = Column(String(50), nullable=True)
    model = Column(String(100), nullable=True)
    persona_mode = Column(Boolean, nullable=False, default=True)
    roleplay_mode = Column(Boolean, nullable=False, default=False)
    api_config_encrypted = Column(Text, nullable=True)
    attempt_count = Column(Integer, nullable=False, default=0)
    processing_started_at = Column(DateTime, nullable=True)
    processing_token = Column(String(64), nullable=True)
    finished_at = Column(DateTime, nullable=True)
    media_analysis_text = Column(Text, nullable=True)
    media_analysis_status = Column(String(20), nullable=True)
    media_analysis_provider = Column(String(50), nullable=True)
    media_analysis_model = Column(String(100), nullable=True)
    status = Column(String(20), nullable=False, default="sent", comment="queued/generating/sent/failed")
    token_count = Column(Integer, nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))

    session = relationship("ChatSession", back_populates="messages")


class Favorite(Base):
    """收藏消息"""
    __tablename__ = "favorites"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    chat_id = Column(Integer, ForeignKey("chat_sessions.id"), nullable=True)
    message_id = Column(Integer, ForeignKey("messages.id"), nullable=True)
    content_preview = Column(Text, nullable=False)
    role = Column(String(20), nullable=True)
    persona_name = Column(String(50), nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))


class MemoryEvent(Base):
    """AI 角色关键记忆事件"""
    __tablename__ = "memory_events"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    persona_id = Column(Integer, ForeignKey("personas.id"), nullable=False)
    event_type = Column(String(30), nullable=False, default="key_event")
    title = Column(String(120), nullable=False)
    description = Column(Text, nullable=True)
    event_time = Column(DateTime, nullable=True)
    reminded_at = Column(DateTime, nullable=True)
    importance = Column(Integer, default=3)
    ai_generated = Column(Boolean, default=False)
    confirmed = Column(Boolean, default=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))


class ActiveMessage(Base):
    """AI 主动消息队列"""
    __tablename__ = "active_messages"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    persona_id = Column(Integer, ForeignKey("personas.id"), nullable=False)
    content = Column(Text, nullable=False)
    trigger_type = Column(String(30), nullable=False, default="manual")
    is_read = Column(Boolean, default=False)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))


class UserPersonaAffinity(Base):
    """预设角色对单个用户的好感度"""
    __tablename__ = "user_persona_affinity"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    persona_id = Column(Integer, ForeignKey("personas.id"), nullable=False)
    score = Column(Integer, default=20)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))


class AppVersion(Base):
    """在线升级版本信息"""
    __tablename__ = "app_versions"

    id = Column(Integer, primary_key=True, autoincrement=True)
    platform = Column(String(30), nullable=False, default="android")
    version = Column(String(30), nullable=False)
    download_url = Column(String(500), nullable=False)
    release_notes = Column(Text, nullable=True)
    file_size = Column(Integer, default=0)
    sha256 = Column(String(128), nullable=True)
    force_update = Column(Boolean, default=False)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))


class UserAgreement(Base):
    """用户协议/隐私政策同意记录"""
    __tablename__ = "user_agreements"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    agreement_type = Column(String(50), nullable=False, comment="terms_of_service / privacy_policy / persona_consent")
    version = Column(String(20), nullable=False, comment="协议版本号")
    agreed_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))


class ComplaintReport(Base):
    """侵权投诉记录"""
    __tablename__ = "complaint_reports"

    id = Column(Integer, primary_key=True, autoincrement=True)
    reporter_name = Column(String(100), nullable=False, comment="投诉人姓名")
    reporter_contact = Column(String(200), nullable=False, comment="投诉人联系方式（邮箱/电话）")
    infringing_content_type = Column(String(50), nullable=False, comment="侵权内容类型：persona/message")
    infringing_content_id = Column(Integer, nullable=True, comment="侵权内容ID")
    description = Column(Text, nullable=False, comment="侵权描述")
    evidence = Column(Text, nullable=True, comment="初步证据（文字说明或链接）")
    status = Column(String(20), default="pending", comment="pending / reviewing / resolved / dismissed")
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))


class ConversationSummary(Base):
    """会话摘要，用于后续长上下文压缩"""
    __tablename__ = "conversation_summaries"

    id = Column(Integer, primary_key=True, autoincrement=True)
    session_id = Column(Integer, ForeignKey("chat_sessions.id"), nullable=False)
    summary = Column(Text, nullable=False)
    message_from_id = Column(Integer, ForeignKey("messages.id"), nullable=True)
    message_to_id = Column(Integer, ForeignKey("messages.id"), nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))


class LlmRequestLog(Base):
    """LLM 请求日志，用于成本、延迟和错误分析"""
    __tablename__ = "llm_request_logs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    provider = Column(String(50), nullable=False)
    model = Column(String(100), nullable=True)
    prompt_tokens = Column(Integer, nullable=True)
    completion_tokens = Column(Integer, nullable=True)
    latency_ms = Column(Integer, nullable=True)
    status = Column(String(30), nullable=False, default="ok")
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))


class ScheduledTask(Base):
    """持久化定时任务，替代进程内 Timer"""
    __tablename__ = "scheduled_tasks"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    persona_id = Column(Integer, ForeignKey("personas.id"), nullable=True)
    task_type = Column(String(50), nullable=False)
    payload = Column(JsonType, nullable=True)
    run_at = Column(DateTime, nullable=False)
    status = Column(String(30), nullable=False, default="pending")
    retry_count = Column(Integer, nullable=False, default=0)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))


class MemoryEmbedding(Base):
    """长期记忆向量扩展点；初期用 JSONB 存储，后续可迁移 pgvector"""
    __tablename__ = "memory_embeddings"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    persona_id = Column(Integer, ForeignKey("personas.id"), nullable=False)
    memory_event_id = Column(Integer, ForeignKey("memory_events.id"), nullable=True)
    content = Column(Text, nullable=False)
    embedding = Column(JsonType, nullable=True)
    importance = Column(Integer, default=3)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
