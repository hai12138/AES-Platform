"""Integration tests for Alembic upgrade/downgrade."""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest
from sqlalchemy import inspect, text

from aes_core.errors import BackupError, ErrorCode
from aes_storage.backup import BackupManager
from aes_core.versioning import STORAGE_SCHEMA_VERSION
from aes_storage.engine import build_sqlite_url, create_engine
from aes_storage.migrate import HEAD_REVISION, current_revision, downgrade_to_base, upgrade_to_head


def test_upgrade_creates_tables_and_version(tmp_path: Path) -> None:
    url = build_sqlite_url(tmp_path / "mig.sqlite3")
    upgrade_to_head(url)
    engine = create_engine(url)
    inspector = inspect(engine)
    assert inspector.has_table("storage_metadata")
    assert inspector.has_table("system_config")
    assert inspector.has_table("alembic_version")
    with engine.connect() as connection:
        version = connection.execute(
            text("SELECT value FROM storage_metadata WHERE key = 'schema_version'")
        ).scalar_one()
    assert int(version) == STORAGE_SCHEMA_VERSION
    assert current_revision(url) == HEAD_REVISION
    engine.dispose()


def test_upgrade_is_idempotent(tmp_path: Path) -> None:
    url = build_sqlite_url(tmp_path / "mig.sqlite3")
    upgrade_to_head(url)
    upgrade_to_head(url)
    assert current_revision(url) == HEAD_REVISION


def test_downgrade_and_reupgrade_roundtrip(tmp_path: Path) -> None:
    url = build_sqlite_url(tmp_path / "mig.sqlite3")
    upgrade_to_head(url)
    downgrade_to_base(url)
    assert current_revision(url) is None
    engine = create_engine(url)
    inspector = inspect(engine)
    assert not inspector.has_table("storage_metadata")
    assert not inspector.has_table("system_config")
    engine.dispose()
    upgrade_to_head(url)
    assert current_revision(url) == HEAD_REVISION
    engine = create_engine(url)
    inspector = inspect(engine)
    assert inspector.has_table("storage_metadata")
    engine.dispose()


def test_downgrade_is_idempotent(tmp_path: Path) -> None:
    url = build_sqlite_url(tmp_path / "mig.sqlite3")
    upgrade_to_head(url)
    downgrade_to_base(url)
    downgrade_to_base(url)
    assert current_revision(url) is None


def test_upgrade_backs_up_existing_database_before_migration(tmp_path: Path) -> None:
    """STORAGE-MODEL §7: migration runs only after the pre-migration state is backed up."""
    url = build_sqlite_url(tmp_path / "mig.sqlite3")
    upgrade_to_head(url)
    downgrade_to_base(url)
    raw = sqlite3.connect(tmp_path / "mig.sqlite3")
    raw.execute("CREATE TABLE pre_migration_marker (k TEXT PRIMARY KEY, v TEXT)")
    raw.execute("INSERT INTO pre_migration_marker VALUES ('keep', 'me')")
    raw.commit()
    raw.close()

    upgrade_to_head(url)

    manager = BackupManager(tmp_path / "backups")
    records = manager.list_records()
    assert records, "migration must back up an existing database first"
    latest = records[-1]
    assert manager.verify(latest) is True
    restored = sqlite3.connect(str(latest.path))
    try:
        row = restored.execute(
            "SELECT v FROM pre_migration_marker WHERE k = 'keep'"
        ).fetchone()
    finally:
        restored.close()
    assert row is not None and row[0] == "me"
    assert current_revision(url) == HEAD_REVISION


def test_upgrade_blocks_when_pre_migration_backup_fails(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """A failed pre-migration backup must block the migration, not proceed unprotected."""
    url = build_sqlite_url(tmp_path / "mig.sqlite3")
    upgrade_to_head(url)
    downgrade_to_base(url)

    def _fail(self: BackupManager, db_path: str | Path, *, label: str = "manual") -> object:
        raise BackupError(ErrorCode.BACKUP_FAILED, "simulated backup failure")

    monkeypatch.setattr(BackupManager, "create_backup", _fail)
    with pytest.raises(BackupError) as exc_info:
        upgrade_to_head(url)
    assert exc_info.value.code is ErrorCode.BACKUP_FAILED
    assert current_revision(url) is None, "migration must not run when the backup failed"


def test_fresh_database_upgrade_needs_no_backup(tmp_path: Path) -> None:
    """A brand-new database has no pre-migration state to protect."""
    url = build_sqlite_url(tmp_path / "fresh.sqlite3")
    upgrade_to_head(url, backup=True)
    assert current_revision(url) == HEAD_REVISION
    assert not (tmp_path / "backups").exists() or not list((tmp_path / "backups").glob("*.sqlite3"))
