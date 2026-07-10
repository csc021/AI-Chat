"""Add durable, idempotent chat job state.

Revision ID: 002
Revises: 001
"""

from alembic import op

revision = "002"
down_revision = "001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    statements = (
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
        """
        UPDATE messages AS message
        SET user_id = chat_session.user_id
        FROM chat_sessions AS chat_session
        WHERE message.session_id = chat_session.id
          AND message.user_id IS NULL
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
        "CREATE INDEX IF NOT EXISTS ix_messages_request_id ON messages(request_id)",
        "CREATE INDEX IF NOT EXISTS ix_messages_queue_recovery ON messages(status, queue_id, updated_at) WHERE role = 'user'",
        """
        CREATE UNIQUE INDEX IF NOT EXISTS uq_messages_user_client_message
        ON messages(user_id, client_message_id)
        WHERE role = 'user' AND client_message_id IS NOT NULL
        """,
    )
    for statement in statements:
        op.execute(statement)


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS uq_messages_user_client_message")
    op.execute("DROP INDEX IF EXISTS ix_messages_queue_recovery")
    op.execute("DROP INDEX IF EXISTS ix_messages_request_id")
    for column in (
        "finished_at",
        "media_analysis_model",
        "media_analysis_provider",
        "media_analysis_status",
        "media_analysis_text",
        "processing_token",
        "processing_started_at",
        "attempt_count",
        "model",
        "roleplay_mode",
        "persona_mode",
        "api_config_encrypted",
        "provider",
        "error_message",
        "error_code",
        "result_message_id",
        "queue_id",
        "request_id",
        "request_fingerprint",
        "user_id",
    ):
        op.execute(f"ALTER TABLE messages DROP COLUMN IF EXISTS {column}")
