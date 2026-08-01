"""Integration tests for the SQLite storage engine."""

from __future__ import annotations

from pathlib import Path

import pytest
from sqlalchemy import text

from aes_core.errors import ErrorCode, StorageNotInitializedError, StorageVersionError
from aes_storage.backup import BackupManager
from aes_storage.engine import (
    build_sqlite_url,
    create_engine,
    fts5_available,
    is_initialized,
    open_storage,
    read_schema_version,
)
from aes_storage.migrate import upgrade_to_head
from aes_storage.models.system_config import SystemConfig


def _db_url(tmp_path: Path, name: str = "test.sqlite3") -> str:
    return build_sqlite_url(tmp_path / name)


def test_build_sqlite_url_normalizes_separators(tmp_path: Path) -> None:
    url = build_sqlite_url(tmp_path / "db" / "x.sqlite3")
    assert url.startswith("sqlite:///")
    assert "/" in url and "\\" not in url


def test_open_uninitialized_storage_raises(tmp_path: Path) -> None:
    url = _db_url(tmp_path)
    with pytest.raises(StorageNotInitializedError) as exc_info:
        open_storage(url)
    assert exc_info.value.code is ErrorCode.STORAGE_UNINITIALIZED


def test_engine_pragmas_and_open_after_migration(tmp_path: Path) -> None:
    url = _db_url(tmp_path)
    upgrade_to_head(url)
    engine = create_engine(url)
    with engine.connect() as connection:
        journal_mode = connection.execute(text("PRAGMA journal_mode")).scalar_one()
        assert journal_mode == "wal"
    engine.dispose()
    assert is_initialized(create_engine(url)) is True
    assert read_schema_version(create_engine(url)) == 1


def test_fts5_available_on_s1_engine(tmp_path: Path) -> None:
    url = _db_url(tmp_path)
    upgrade_to_head(url)
    engine = create_engine(url)
    assert fts5_available(engine) is True
    engine.dispose()


def test_open_storage_returns_handle_with_session(tmp_path: Path) -> None:
    url = _db_url(tmp_path)
    upgrade_to_head(url)
    handle = open_storage(url)
    assert handle.schema_version == 1
    with handle.session() as session:
        session.add(SystemConfig(key="k1", value="v1", scope="user"))
    assert handle.session_factory().get(SystemConfig, "k1").value == "v1"
    handle.close()


def test_session_rollback_on_error(tmp_path: Path) -> None:
    url = _db_url(tmp_path)
    upgrade_to_head(url)
    handle = open_storage(url)
    with pytest.raises(RuntimeError):
        with handle.session() as session:
            session.add(SystemConfig(key="rollback", value="x", scope="user"))
            raise RuntimeError("boom")
    assert handle.session_factory().get(SystemConfig, "rollback") is None
    handle.close()


def test_storage_version_too_new_rejected(tmp_path: Path) -> None:
    url = _db_url(tmp_path)
    upgrade_to_head(url)
    engine = create_engine(url)
    with engine.begin() as connection:
        connection.execute(
            text("UPDATE storage_metadata SET value = '2' WHERE key = 'schema_version'")
        )
    engine.dispose()
    with pytest.raises(StorageVersionError) as exc_info:
        open_storage(url)
    assert exc_info.value.actual == 2
    assert exc_info.value.current == 1


def test_storage_version_too_old_rejected(tmp_path: Path) -> None:
    url = _db_url(tmp_path)
    upgrade_to_head(url)
    engine = create_engine(url)
    with engine.begin() as connection:
        connection.execute(
            text("UPDATE storage_metadata SET value = '0' WHERE key = 'schema_version'")
        )
    engine.dispose()
    with pytest.raises(StorageVersionError) as exc_info:
        open_storage(url)
    assert "upgrade" in exc_info.value.message


def test_backup_before_open_is_consistent(tmp_path: Path) -> None:
    """A backup taken while the engine is open must be a consistent snapshot."""
    url = _db_url(tmp_path)
    upgrade_to_head(url)
    handle = open_storage(url)
    with handle.session() as session:
        session.add(SystemConfig(key="snap", value="v", scope="user"))
    backup_root = tmp_path / "backups"
    manager = BackupManager(backup_root)
    record = manager.create_backup(tmp_path / "test.sqlite3", label="snapshot")
    assert manager.verify(record) is True
    handle.close()
