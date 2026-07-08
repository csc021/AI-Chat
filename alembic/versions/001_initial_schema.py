"""Initial schema — baseline migration capturing all production tables.

This replaces runtime schema patches in main.py:_ensure_runtime_schema().
"""
from alembic import op
import sqlalchemy as sa

revision = "001"
down_revision = None
branch_labels = None
depends_on = None

from alembic import op


def upgrade() -> None:
    # ── users ──
    op.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id SERIAL PRIMARY KEY,
            phone VARCHAR(20) UNIQUE,
            email VARCHAR(100) UNIQUE,
            password_hash VARCHAR(255) NOT NULL,
            nickname VARCHAR(50) NOT NULL,
            avatar VARCHAR(500),
            balance INTEGER DEFAULT 0,
            created_at TIMESTAMP WITH TIME ZONE DEFAULT now()
        )
    """)

    # ── personas ──
    op.execute("""
        CREATE TABLE IF NOT EXISTS personas (
            id SERIAL PRIMARY KEY,
            user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            name VARCHAR(50) NOT NULL,
            avatar VARCHAR(500),
            persona_data JSONB,
            source_text TEXT,
            source_type VARCHAR(20) DEFAULT 'uploaded',
            created_at TIMESTAMP WITH TIME ZONE DEFAULT now()
        )
    """)

    # ── chat_sessions ──
    op.execute("""
        CREATE TABLE IF NOT EXISTS chat_sessions (
            id SERIAL PRIMARY KEY,
            user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            persona_id INTEGER NOT NULL REFERENCES personas(id) ON DELETE CASCADE,
            title VARCHAR(100),
            created_at TIMESTAMP WITH TIME ZONE DEFAULT now()
        )
    """)

    # ── messages ──
    op.execute("""
        CREATE TABLE IF NOT EXISTS messages (
            id SERIAL PRIMARY KEY,
            session_id INTEGER NOT NULL REFERENCES chat_sessions(id) ON DELETE CASCADE,
            role VARCHAR(10) NOT NULL,
            content TEXT NOT NULL,
            message_type VARCHAR(20) NOT NULL DEFAULT 'text',
            media_url VARCHAR(500),
            client_message_id VARCHAR(64),
            status VARCHAR(20) NOT NULL DEFAULT 'sent',
            token_count INTEGER,
            created_at TIMESTAMP WITH TIME ZONE DEFAULT now(),
            updated_at TIMESTAMP WITH TIME ZONE DEFAULT now()
        )
    """)
    op.execute(
        "CREATE INDEX IF NOT EXISTS ix_messages_session ON messages(session_id)"
    )
    op.execute(
        "CREATE INDEX IF NOT EXISTS ix_messages_client_id ON messages(client_message_id)"
    )

    # ── favorites ──
    op.execute("""
        CREATE TABLE IF NOT EXISTS favorites (
            id SERIAL PRIMARY KEY,
            user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            chat_id INTEGER REFERENCES chat_sessions(id),
            message_id INTEGER REFERENCES messages(id),
            content_preview TEXT NOT NULL,
            role VARCHAR(20),
            persona_name VARCHAR(50),
            created_at TIMESTAMP WITH TIME ZONE DEFAULT now()
        )
    """)

    # ── memory_events ──
    op.execute("""
        CREATE TABLE IF NOT EXISTS memory_events (
            id SERIAL PRIMARY KEY,
            user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            persona_id INTEGER NOT NULL REFERENCES personas(id) ON DELETE CASCADE,
            event_type VARCHAR(30) NOT NULL DEFAULT 'key_event',
            title VARCHAR(120) NOT NULL,
            description TEXT,
            event_time TIMESTAMP WITH TIME ZONE,
            importance INTEGER DEFAULT 3,
            ai_generated BOOLEAN DEFAULT FALSE,
            confirmed BOOLEAN DEFAULT TRUE,
            created_at TIMESTAMP WITH TIME ZONE DEFAULT now(),
            updated_at TIMESTAMP WITH TIME ZONE DEFAULT now()
        )
    """)

    # ── active_messages ──
    op.execute("""
        CREATE TABLE IF NOT EXISTS active_messages (
            id SERIAL PRIMARY KEY,
            user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            persona_id INTEGER NOT NULL REFERENCES personas(id) ON DELETE CASCADE,
            content TEXT NOT NULL,
            trigger_type VARCHAR(30) NOT NULL DEFAULT 'manual',
            is_read BOOLEAN DEFAULT FALSE,
            created_at TIMESTAMP WITH TIME ZONE DEFAULT now()
        )
    """)

    # ── user_persona_affinity ──
    op.execute("""
        CREATE TABLE IF NOT EXISTS user_persona_affinity (
            id SERIAL PRIMARY KEY,
            user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            persona_id INTEGER NOT NULL REFERENCES personas(id) ON DELETE CASCADE,
            score INTEGER DEFAULT 20,
            created_at TIMESTAMP WITH TIME ZONE DEFAULT now(),
            updated_at TIMESTAMP WITH TIME ZONE DEFAULT now()
        )
    """)
    op.execute(
        "CREATE INDEX IF NOT EXISTS ix_affinity_user_persona "
        "ON user_persona_affinity(user_id, persona_id)"
    )

    # ── app_versions ──
    op.execute("""
        CREATE TABLE IF NOT EXISTS app_versions (
            id SERIAL PRIMARY KEY,
            platform VARCHAR(30) NOT NULL DEFAULT 'android',
            version VARCHAR(30) NOT NULL,
            download_url VARCHAR(500) NOT NULL,
            release_notes TEXT,
            file_size INTEGER DEFAULT 0,
            sha256 VARCHAR(128),
            force_update BOOLEAN DEFAULT FALSE,
            created_at TIMESTAMP WITH TIME ZONE DEFAULT now()
        )
    """)

    # ── user_agreements ──
    op.execute("""
        CREATE TABLE IF NOT EXISTS user_agreements (
            id SERIAL PRIMARY KEY,
            user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            agreement_type VARCHAR(50) NOT NULL,
            version VARCHAR(20) NOT NULL,
            agreed_at TIMESTAMP WITH TIME ZONE DEFAULT now()
        )
    """)

    # ── complaint_reports ──
    op.execute("""
        CREATE TABLE IF NOT EXISTS complaint_reports (
            id SERIAL PRIMARY KEY,
            reporter_name VARCHAR(100) NOT NULL,
            reporter_contact VARCHAR(200) NOT NULL,
            infringing_content_type VARCHAR(50) NOT NULL,
            infringing_content_id INTEGER,
            description TEXT NOT NULL,
            evidence TEXT,
            status VARCHAR(20) DEFAULT 'pending',
            created_at TIMESTAMP WITH TIME ZONE DEFAULT now()
        )
    """)

    # ── llm_request_logs ──
    op.execute("""
        CREATE TABLE IF NOT EXISTS llm_request_logs (
            id SERIAL PRIMARY KEY,
            user_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
            provider VARCHAR(50) NOT NULL,
            model VARCHAR(100),
            prompt_tokens INTEGER,
            completion_tokens INTEGER,
            latency_ms INTEGER,
            status VARCHAR(30) NOT NULL DEFAULT 'ok',
            created_at TIMESTAMP WITH TIME ZONE DEFAULT now()
        )
    """)

    # ── conversation_summaries ──
    op.execute("""
        CREATE TABLE IF NOT EXISTS conversation_summaries (
            id SERIAL PRIMARY KEY,
            session_id INTEGER NOT NULL REFERENCES chat_sessions(id) ON DELETE CASCADE,
            summary TEXT NOT NULL,
            message_from_id INTEGER REFERENCES messages(id) ON DELETE SET NULL,
            message_to_id INTEGER REFERENCES messages(id) ON DELETE SET NULL,
            created_at TIMESTAMP WITH TIME ZONE DEFAULT now()
        )
    """)

    # ── scheduled_tasks ──
    op.execute("""
        CREATE TABLE IF NOT EXISTS scheduled_tasks (
            id SERIAL PRIMARY KEY,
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
    """)
    op.execute(
        "CREATE INDEX IF NOT EXISTS ix_scheduled_tasks_due "
        "ON scheduled_tasks(status, run_at)"
    )

    # ── memory_embeddings ──
    op.execute("""
        CREATE TABLE IF NOT EXISTS memory_embeddings (
            id SERIAL PRIMARY KEY,
            user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            persona_id INTEGER NOT NULL REFERENCES personas(id) ON DELETE CASCADE,
            memory_event_id INTEGER REFERENCES memory_events(id) ON DELETE SET NULL,
            content TEXT NOT NULL,
            embedding JSONB,
            importance INTEGER DEFAULT 3,
            created_at TIMESTAMP WITH TIME ZONE DEFAULT now()
        )
    """)


def downgrade() -> None:
    for tbl in (
        "memory_embeddings", "scheduled_tasks", "conversation_summaries",
        "llm_request_logs", "complaint_reports", "user_agreements",
        "app_versions", "user_persona_affinity", "active_messages",
        "memory_events", "favorites", "messages", "chat_sessions",
        "personas", "users",
    ):
        op.execute(f"DROP TABLE IF EXISTS {tbl} CASCADE")
