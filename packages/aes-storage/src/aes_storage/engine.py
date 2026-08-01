"""SQLite engine creation, storage version verification and session handling."""

from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Iterator

from sqlalchemy import Engine, create_engine as sa_create_engine, event, inspect, text
from sqlalchemy.orm import Session, sessionmaker

from aes_core.errors import ErrorCode, StorageError, StorageNotInitializedError
from aes_core.versioning import (
    MIN_SUPPORTED_STORAGE_SCHEMA_VERSION,
    STORAGE_SCHEMA_VERSION,
    check_storage_compatibility,
)


def _adapt_datetime(value: datetime) -> str:
    """SQLite adapter matching SQLAlchemy's storage format.

    Python 3.12 deprecated the sqlite3 default datetime adapter; registering an
    explicit adapter keeps raw SQL inserts (e.g. migration seeding) warning-free
    and round-trip compatible with SQLAlchemy's DATETIME result processing.
    """
    return value.strftime("%Y-%m-%d %H:%M:%S.%f")


sqlite3.register_adapter(datetime, _adapt_datetime)

def build_sqlite_url(path: str | Path) -> str:
    """Build a SQLAlchemy sqlite URL that works on Windows and POSIX."""
    resolved = Path(path).expanduser().resolve()
    return f"sqlite:///{resolved.as_posix()}"


def create_engine(
    url: str,
    *,
    wal: bool = True,
    busy_timeout_ms: int = 5000,
    foreign_keys: bool = True,
) -> Engine:
    """Create a SQLAlchemy engine with S1 runtime pragmas."""
    ensure_storage_parent(url)
    connect_args = {
        "check_same_thread": False,
        "timeout": max(1.0, busy_timeout_ms / 1000.0),
    }
    engine = sa_create_engine(url, connect_args=connect_args, future=True)

    @event.listens_for(engine, "connect")
    def _set_pragmas(dbapi_connection: object, _record: object) -> None:  # noqa: ANN001
        cursor = dbapi_connection.cursor()
        try:
            cursor.execute(f"PRAGMA foreign_keys={'ON' if foreign_keys else 'OFF'}")
            if wal:
                cursor.execute("PRAGMA journal_mode=WAL")
            cursor.execute(f"PRAGMA busy_timeout={int(busy_timeout_ms)}")
        finally:
            cursor.close()

    return engine


def ensure_storage_parent(url: str) -> None:
    """Create the parent directory of a sqlite:/// file URL (not for :memory:)."""
    if not url.startswith("sqlite:///"):
        return
    database = url[len("sqlite:///") :]
    if database == ":memory:":
        return
    if database:
        Path(database).parent.mkdir(parents=True, exist_ok=True)


def is_initialized(engine: Engine) -> bool:
    return inspect(engine).has_table("storage_metadata")


def read_schema_version(engine: Engine) -> int | None:
    with engine.connect() as connection:
        row = connection.execute(
            text("SELECT value FROM storage_metadata WHERE key = 'schema_version'")
        ).fetchone()
    return int(row[0]) if row else None


def fts5_available(engine: Engine) -> bool:
    """Return True when the SQLite runtime connected to `engine` supports FTS5.

    S1 establishes FTS5 availability as part of the storage foundation; full
    text-index maintenance and retrieval are delivered in S7.
    """
    try:
        with engine.connect() as connection:
            connection.execute(
                text(
                    "CREATE VIRTUAL TABLE _aes_fts5_probe USING fts5(probe)"
                )
            )
            connection.execute(
                text("INSERT INTO _aes_fts5_probe(probe) VALUES ('ok')")
            )
            count = connection.execute(
                text(
                    "SELECT COUNT(*) FROM _aes_fts5_probe "
                    "WHERE _aes_fts5_probe MATCH 'ok'"
                )
            ).scalar_one()
            connection.execute(text("DROP TABLE _aes_fts5_probe"))
        return count == 1
    except Exception:
        return False


@dataclass
class StorageHandle:
    engine: Engine
    session_factory: sessionmaker[Session]
    schema_version: int

    @contextmanager
    def session(self) -> Iterator[Session]:
        session = self.session_factory()
        try:
            yield session
            session.commit()
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()

    def close(self) -> None:
        self.engine.dispose()


def session_factory(engine: Engine) -> sessionmaker[Session]:
    return sessionmaker(bind=engine, expire_on_commit=False)


def open_storage(
    url: str,
    *,
    current: int = STORAGE_SCHEMA_VERSION,
    min_supported: int = MIN_SUPPORTED_STORAGE_SCHEMA_VERSION,
) -> StorageHandle:
    """Open storage, verifying initialization and schema version compatibility."""
    engine = create_engine(url)
    try:
        if not is_initialized(engine):
            raise StorageNotInitializedError(
                f"storage {url} is not initialized; run migrations (upgrade_to_head) first"
            )
        version = read_schema_version(engine)
        if version is None:
            raise StorageNotInitializedError(f"storage {url} has no schema_version")
        check_storage_compatibility(version, current=current, min_supported=min_supported)
        return StorageHandle(engine=engine, session_factory=session_factory(engine), schema_version=version)
    except Exception:
        engine.dispose()
        raise
