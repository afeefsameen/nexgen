"""Alembic async environment configuration."""

from __future__ import annotations

import asyncio
from logging.config import fileConfig
from pathlib import Path

from alembic import context
from sqlalchemy import pool
from sqlalchemy.engine import Connection
from sqlalchemy.ext.asyncio import async_engine_from_config

from nexgile_api.core.config import get_settings
from nexgile_api.core.db import Base, _enable_sqlite_pragmas

# Import all ORM models so Base.metadata is populated
from nexgile_api.modules.accounts import models as _accounts_models  # noqa: F401
from nexgile_api.modules.advisor import models as _advisor_models  # noqa: F401
from nexgile_api.modules.approvals import models as _approvals_models  # noqa: F401
from nexgile_api.modules.audit import models as _audit_models  # noqa: F401
from nexgile_api.modules.configs import models as _configs_models  # noqa: F401
from nexgile_api.modules.documents import models as _documents_models  # noqa: F401
from nexgile_api.modules.goals import models as _goals_models  # noqa: F401
from nexgile_api.modules.households import models as _households_models  # noqa: F401
from nexgile_api.modules.identity import models as _identity_models  # noqa: F401
from nexgile_api.modules.jobs import models as _jobs_models  # noqa: F401
from nexgile_api.modules.plans import models as _plans_models  # noqa: F401
from nexgile_api.modules.portfolio import models as _portfolio_models  # noqa: F401

config = context.config
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata


def _get_url() -> str:
    return get_settings().database_url


def run_migrations_offline() -> None:
    """Run migrations in 'offline' mode."""
    context.configure(
        url=_get_url(),
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        render_as_batch=True,
    )
    with context.begin_transaction():
        context.run_migrations()


def do_run_migrations(connection: Connection) -> None:
    """Run migrations against an active connection."""
    context.configure(
        connection=connection,
        target_metadata=target_metadata,
        render_as_batch=True,
    )
    with context.begin_transaction():
        context.run_migrations()


async def run_async_migrations() -> None:
    """Run migrations using an async SQLAlchemy engine."""
    db_url = _get_url()
    if db_url.startswith("sqlite") and ":memory:" not in db_url:
        db_path_str = db_url.split("///", 1)[-1]
        if db_path_str:
            Path(db_path_str).parent.mkdir(parents=True, exist_ok=True)

    section = config.get_section(config.config_ini_section, {})
    section["sqlalchemy.url"] = db_url

    connectable = async_engine_from_config(
        section,
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )
    from sqlalchemy import event

    event.listen(connectable.sync_engine, "connect", _enable_sqlite_pragmas)

    async with connectable.connect() as connection:
        await connection.run_sync(do_run_migrations)

    await connectable.dispose()


def run_migrations_online() -> None:
    """Run migrations in 'online' mode."""
    asyncio.run(run_async_migrations())


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
