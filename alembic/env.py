"""Alembic 迁移环境 — 读取项目配置和所有模型元数据。"""

from __future__ import annotations

import os
from logging.config import fileConfig
from pathlib import Path

from alembic import context
from dotenv import load_dotenv
from sqlalchemy import engine_from_config, pool

# 加载项目 .env（与 app/config.py 一致的路径）
load_dotenv(Path(__file__).resolve().parents[1] / ".env")

# Alembic Config 对象
config = context.config

# 用 .env 中的真实 DATABASE_URL 覆盖 alembic.ini 中的占位符
database_url = os.getenv("DATABASE_URL", config.get_main_option("sqlalchemy.url"))
if database_url:
    database_url = database_url.replace("postgresql+asyncpg://", "postgresql+psycopg2://")
    database_url = database_url.replace("%", "%%")   # <--- 新增这一行
    config.set_main_option("sqlalchemy.url", database_url)

# 配置日志
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# 导入所有模型的 Base metadata，让 autogenerate 能检测表结构
from app.database import Base  # noqa: E402
from app.models import models  # noqa: E402, F401

target_metadata = Base.metadata


def run_migrations_offline() -> None:
    """离线模式：生成 SQL 脚本而不连接数据库。"""
    url = config.get_main_option("sqlalchemy.url")
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """在线模式：连接数据库并执行迁移。"""
    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )
    with connectable.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            compare_type=True,
            compare_server_default=True,
        )
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
