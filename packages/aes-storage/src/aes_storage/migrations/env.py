"""Alembic environment (programmatic URL via config.attributes['sqlite_url'])."""

from __future__ import annotations

from alembic import context
from sqlalchemy import create_engine, pool

from aes_storage.models import Base
from aes_storage.models import metadata as _metadata  # noqa: F401
from aes_storage.models import system_config as _system_config  # noqa: F401

target_metadata = Base.metadata
config = context.config


def _database_url() -> str:
    return config.attributes.get("sqlite_url") or config.get_main_option("sqlalchemy.url")


def run_migrations_offline() -> None:
    context.configure(
        url=_database_url(),
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    engine = create_engine(_database_url(), poolclass=pool.NullPool)
    with engine.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata)
        with context.begin_transaction():
            context.run_migrations()
    engine.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
