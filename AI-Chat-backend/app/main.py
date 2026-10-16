# AI 人格聊天 App — 后端
#
# 启动: uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

import logging
import os
import time
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.encoders import jsonable_encoder
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text
from app.database import engine, Base
from app.logging_utils import configure_logging, new_request_id, set_request_id
from app.middleware.rate_limit import RateLimitMiddleware
from app.routers import auth, chat, favorites, legal, media, memory, messages, persona, system, update, user, ws
from app.managers.connection_manager import manager as ws_manager
from app.managers.worker_manager import llm_worker_manager
from app.llm.providers import list_providers, DEFAULT_PROVIDER
from app.infra.redis_client import redis_client

configure_logging()
logger = logging.getLogger("app.http")

# 静态文件目录
STATIC_DIR = Path(__file__).resolve().parent.parent / "static"
STATIC_DIR.mkdir(parents=True, exist_ok=True)
(STATIC_DIR / "avatars").mkdir(parents=True, exist_ok=True)
(STATIC_DIR / "chat-images").mkdir(parents=True, exist_ok=True)
(STATIC_DIR / "chat-audio").mkdir(parents=True, exist_ok=True)
(STATIC_DIR / "chat-videos").mkdir(parents=True, exist_ok=True)


def _validate_runtime_security_config() -> None:
    if os.getenv("APP_ENV", "development").strip().lower() not in {"prod", "production"}:
        return
    required = (
        "DATABASE_URL",
        "SECRET_KEY",
        "CHAT_CREDENTIAL_ENCRYPTION_KEY",
        "CHAT_REQUEST_FINGERPRINT_KEY",
    )
    missing = []
    for name in required:
        value = os.getenv(name, "").strip()
        lowered = value.lower()
        if (
            len(value) < 24
            or "replace_with" in lowered
            or "change-in-production" in lowered
            or lowered.startswith("your_")
        ):
            missing.append(name)
    if missing:
        raise RuntimeError(
            "production security configuration is missing or unsafe: "
            + ", ".join(missing)
        )
    if os.getenv("REDIS_ALLOW_MEMORY_FALLBACK", "false").lower() in {"1", "true", "yes"}:
        raise RuntimeError("REDIS_ALLOW_MEMORY_FALLBACK must be false in production")
    if os.getenv("ALLOW_INSECURE_CUSTOM_API_ENDPOINTS", "false").lower() in {"1", "true", "yes"}:
        raise RuntimeError("insecure custom API endpoints are forbidden in production")


def _run_db_migrations() -> None:
    """Run database migrations.

    Alembic is the default and required production path. create_all remains
    available only when DB_USE_ALEMBIC=false for isolated local experiments.
    """
    use_alembic = os.getenv("DB_USE_ALEMBIC", "true").lower() in {"1", "true", "yes"}
    if use_alembic:
        from alembic.config import Config
        from alembic import command
        alembic_cfg = Config(
            Path(__file__).resolve().parent.parent / "alembic.ini"
        )
        command.upgrade(alembic_cfg, "head")
    else:
        Base.metadata.create_all(bind=engine)


def _ensure_runtime_schema() -> None:
    """Repair critical schema drift in existing deployments.

    Some production databases were created before the architecture migration.
    If Alembic's version table is out of sync, the app can start while tables
    still miss columns used by the current ORM models. These idempotent patches
    keep startup safe and make message/persona routes usable again.
    """
    statements = [
        "ALTER TABLE messages ADD COLUMN IF NOT EXISTS message_type VARCHAR(20) NOT NULL DEFAULT 'text'",
        "ALTER TABLE messages ADD COLUMN IF NOT EXISTS media_url VARCHAR(500)",
        "ALTER TABLE messages ADD COLUMN IF NOT EXISTS client_message_id VARCHAR(64)",
        "ALTER TABLE messages ADD COLUMN IF NOT EXISTS user_id INTEGER REFERENCES users(id) ON DELETE CASCADE",
        "ALTER TABLE messages ADD COLUMN IF NOT EXISTS request_id VARCHAR(64)",
        "ALTER TABLE messages ADD COLUMN IF NOT EXISTS request_fingerprint VARCHAR(64)",
        "ALTER TABLE messages ADD COLUMN IF NOT EXISTS queue_id VARCHAR(64)",
        "ALTER TABLE messages ADD COLUMN IF NOT EXISTS result_message_id INTEGER REFERENCES messages(id) ON DELETE SET NULL",
        "ALTER TABLE messages ADD COLUMN IF NOT EXISTS error_code VARCHAR(64)",
        "ALTER TABLE messages ADD COLUMN IF NOT EXISTS error_message TEXT",
        "ALTER TABLE messages ADD COLUMN IF NOT EXISTS provider VARCHAR(50)",
        "ALTER TABLE messages ADD COLUMN IF NOT EXISTS model VARCHAR(100)",
        "ALTER TABLE messages ADD COLUMN IF NOT EXISTS persona_mode BOOLEAN NOT NULL DEFAULT TRUE",
        "ALTER TABLE messages ADD COLUMN IF NOT EXISTS roleplay_mode BOOLEAN NOT NULL DEFAULT FALSE",
        "ALTER TABLE messages ADD COLUMN IF NOT EXISTS api_config_encrypted TEXT",
        "ALTER TABLE messages ADD COLUMN IF NOT EXISTS attempt_count INTEGER NOT NULL DEFAULT 0",
        "ALTER TABLE messages ADD COLUMN IF NOT EXISTS processing_started_at TIMESTAMP WITH TIME ZONE",
        "ALTER TABLE messages ADD COLUMN IF NOT EXISTS processing_token VARCHAR(64)",
        "ALTER TABLE messages ADD COLUMN IF NOT EXISTS finished_at TIMESTAMP WITH TIME ZONE",
        "ALTER TABLE messages ADD COLUMN IF NOT EXISTS media_analysis_text TEXT",
        "ALTER TABLE messages ADD COLUMN IF NOT EXISTS media_analysis_status VARCHAR(20)",
        "ALTER TABLE messages ADD COLUMN IF NOT EXISTS media_analysis_provider VARCHAR(50)",
        "ALTER TABLE messages ADD COLUMN IF NOT EXISTS media_analysis_model VARCHAR(100)",
        "ALTER TABLE messages ADD COLUMN IF NOT EXISTS status VARCHAR(20) NOT NULL DEFAULT 'sent'",
        "ALTER TABLE messages ADD COLUMN IF NOT EXISTS token_count INTEGER",
        "ALTER TABLE messages ADD COLUMN IF NOT EXISTS updated_at TIMESTAMP WITH TIME ZONE DEFAULT now()",
        "ALTER TABLE memory_events ADD COLUMN IF NOT EXISTS reminded_at TIMESTAMP WITH TIME ZONE",
        """
        CREATE TABLE IF NOT EXISTS conversation_summaries (
            id INTEGER GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
            session_id INTEGER NOT NULL REFERENCES chat_sessions(id) ON DELETE CASCADE,
            summary TEXT NOT NULL,
            message_from_id INTEGER REFERENCES messages(id) ON DELETE SET NULL,
            message_to_id INTEGER REFERENCES messages(id) ON DELETE SET NULL,
            created_at TIMESTAMP WITH TIME ZONE DEFAULT now()
        )
        """,
        """
        CREATE TABLE IF NOT EXISTS llm_request_logs (
            id INTEGER GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
            user_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
            provider VARCHAR(50) NOT NULL,
            model VARCHAR(100),
            prompt_tokens INTEGER,
            completion_tokens INTEGER,
            latency_ms INTEGER,
            status VARCHAR(30) NOT NULL DEFAULT 'ok',
            created_at TIMESTAMP WITH TIME ZONE DEFAULT now()
        )
        """,
        """
        CREATE TABLE IF NOT EXISTS scheduled_tasks (
            id INTEGER GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
            user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            persona_id INTEGER REFERENCES personas(id) ON DELETE CASCADE,
            task_type VARCHAR(50) NOT NULL,
            payload JSONB,
            run_at TIMESTAMP WITH TIME ZONE NOT NULL,
            status VARCHAR(30) NOT NULL DEFAULT 'pending',
            retry_count INTEGER NOT NULL DEFAULT 0,
            created_at TIMESTAMP WITH TIME ZONE DEFAULT now(),
            updated_at TIMESTAMP WITH TIME ZONE DEFAULT now()
        )
        """,
        """
        CREATE TABLE IF NOT EXISTS memory_embeddings (
            id INTEGER GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
            user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            persona_id INTEGER NOT NULL REFERENCES personas(id) ON DELETE CASCADE,
            memory_event_id INTEGER REFERENCES memory_events(id) ON DELETE SET NULL,
            content TEXT NOT NULL,
            embedding JSONB,
            importance INTEGER DEFAULT 3,
            created_at TIMESTAMP WITH TIME ZONE DEFAULT now()
        )
        """,
        """
        UPDATE messages AS message
        SET user_id = chat_session.user_id
        FROM chat_sessions AS chat_session
        WHERE message.session_id = chat_session.id AND message.user_id IS NULL
        """,
        """
        WITH ranked AS (
            SELECT id, ROW_NUMBER() OVER (
                PARTITION BY user_id, client_message_id ORDER BY id
            ) AS duplicate_rank
            FROM messages
            WHERE role = 'user' AND client_message_id IS NOT NULL
        )
        UPDATE messages AS message
        SET client_message_id = NULL
        FROM ranked
        WHERE message.id = ranked.id AND ranked.duplicate_rank > 1
        """,
        "CREATE INDEX IF NOT EXISTS ix_messages_client_message_id ON messages(client_message_id)",
        "CREATE INDEX IF NOT EXISTS ix_messages_request_id ON messages(request_id)",
        "CREATE INDEX IF NOT EXISTS ix_messages_queue_recovery ON messages(status, queue_id, updated_at) WHERE role = 'user'",
        """
        CREATE UNIQUE INDEX IF NOT EXISTS uq_messages_user_client_message
        ON messages(user_id, client_message_id)
        WHERE role = 'user' AND client_message_id IS NOT NULL
        """,
        "CREATE INDEX IF NOT EXISTS ix_scheduled_tasks_due ON scheduled_tasks(status, run_at)",
    ]
    with engine.begin() as conn:
        for statement in statements:
            conn.execute(text(statement))


@asynccontextmanager
async def lifespan(app: FastAPI):
    """启动时执行数据库迁移并启动后台任务扫描器"""
    _validate_runtime_security_config()
    _run_db_migrations()
    _ensure_runtime_schema()
    from app.managers.task_scanner import scanner
    scanner.start()
    llm_worker_manager.start()
    try:
        yield
    finally:
        llm_worker_manager.stop()
        scanner.stop()


app = FastAPI(
    title="镜",
    description="AI人格复刻 — 镜中见你，话中见心",
    version="0.1.0",
    lifespan=lifespan,
)


@app.exception_handler(HTTPException)
async def http_exception_logging(request: Request, exc: HTTPException):
    request_id = request.headers.get("X-Request-ID") or new_request_id()
    set_request_id(request_id)
    if exc.status_code >= 500:
        cause = exc.__cause__
        logger.error(
            "http_exception method=%s path=%s status=%s detail=%s cause=%s",
            request.method,
            request.url.path,
            exc.status_code,
            exc.detail,
            repr(cause) if cause else "-",
            exc_info=(type(cause), cause, cause.__traceback__) if cause else None,
        )
    if isinstance(exc.detail, dict) and exc.detail.get("type") == "chat_error":
        content = dict(exc.detail)
        content.setdefault("request_id", request_id)
        content.setdefault("retryable", False)
        content.setdefault("error_code", content.get("code"))
        content.setdefault("content", content.get("message"))
        content.setdefault("detail", content.get("message"))
    else:
        content = {"detail": exc.detail, "request_id": request_id}
    return JSONResponse(
        status_code=exc.status_code,
        content=content,
        headers={"X-Request-ID": request_id, **(exc.headers or {})},
    )


@app.exception_handler(RequestValidationError)
async def request_validation_error(request: Request, exc: RequestValidationError):
    request_id = request.headers.get("X-Request-ID") or new_request_id()
    set_request_id(request_id)
    if request.url.path == "/chat/send":
        body = exc.body if isinstance(exc.body, dict) else {}
        message = "聊天请求参数无效"
        return JSONResponse(
            status_code=422,
            content={
                "type": "chat_error",
                "version": 2,
                "request_id": request_id,
                "client_message_id": body.get("client_message_id"),
                "session_id": body.get("session_id"),
                "user_message_id": None,
                "status": "failed",
                "code": "BAD_MESSAGE",
                "message": message,
                "retryable": False,
                "error_code": "BAD_MESSAGE",
                "content": message,
                "detail": message,
            },
            headers={"X-Request-ID": request_id},
        )
    return JSONResponse(
        status_code=422,
        content={"detail": jsonable_encoder(exc.errors()), "request_id": request_id},
        headers={"X-Request-ID": request_id},
    )


@app.middleware("http")
async def request_error_logging(request: Request, call_next):
    request_id = request.headers.get("X-Request-ID") or new_request_id()
    set_request_id(request_id)
    started = time.perf_counter()
    path = request.url.path
    method = request.method
    client = request.client.host if request.client else "-"

    try:
        response = await call_next(request)
    except Exception:
        elapsed_ms = int((time.perf_counter() - started) * 1000)
        logger.exception(
            "unhandled_http_exception method=%s path=%s elapsed_ms=%s client=%s",
            method,
            path,
            elapsed_ms,
            client,
        )
        return JSONResponse(
            status_code=500,
            content={"detail": "internal server error", "request_id": request_id},
            headers={"X-Request-ID": request_id},
        )

    elapsed_ms = int((time.perf_counter() - started) * 1000)
    response.headers["X-Request-ID"] = request_id
    if response.status_code >= 500:
        logger.error(
            "http_5xx_response method=%s path=%s status=%s elapsed_ms=%s client=%s",
            method,
            path,
            response.status_code,
            elapsed_ms,
            client,
        )
    return response


app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.add_middleware(RateLimitMiddleware)

# 注册路由
app.include_router(auth.router)
app.include_router(chat.router)
app.include_router(persona.router)
app.include_router(user.router)
app.include_router(legal.router)
app.include_router(favorites.router)
app.include_router(memory.router)
app.include_router(media.router)
app.include_router(messages.router)
app.include_router(system.router)
app.include_router(update.router)
app.include_router(ws.router)

# 挂载静态文件目录（头像等）
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


@app.get("/")
def root():
    return {"app": "镜", "message": "镜中见你，话中见心", "version": "0.2.0"}


@app.get("/health")
async def health():
    return {
        "status": "ok",
        "redis": "ok" if redis_client.ping() else "unavailable",
        "websocket": ws_manager.get_active_connections(),
        "llm_workers": llm_worker_manager.status(),
    }


@app.get("/llm/providers")
def llm_providers():
    """查看已配置的 LLM 提供商状态"""
    return {
        "default": DEFAULT_PROVIDER,
        "providers": list_providers(),
    }
