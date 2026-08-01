"""Integration tests for backup, verification and restore."""

from __future__ import annotations

from pathlib import Path

import pytest

from aes_core.errors import ErrorCode, BackupError
from aes_storage.backup import BackupManager
from aes_storage.config_store import ConfigStore
from aes_storage.engine import build_sqlite_url, open_storage
from aes_storage.migrate import upgrade_to_head


def _seeded(tmp_path: Path) -> tuple[Path, BackupManager, str]:
    db_path = tmp_path / "data.sqlite3"
    url = build_sqlite_url(db_path)
    upgrade_to_head(url)
    handle = open_storage(url)
    store = ConfigStore(handle.session_factory)
    store.set("alpha", "1")
    handle.close()
    return db_path, BackupManager(tmp_path / "backups"), url


def test_backup_verify_and_restore(tmp_path: Path) -> None:
    db_path, manager, url = _seeded(tmp_path)
    record = manager.create_backup(db_path, label="before-change")
    assert manager.verify(record) is True
    assert record in manager.list_records() or any(r.backup_id == record.backup_id for r in manager.list_records())

    handle = open_storage(url)
    store = ConfigStore(handle.session_factory)
    store.set("alpha", "changed")
    assert store.get("alpha") == "changed"
    handle.close()

    manager.restore(record, target_db_path=db_path)
    handle = open_storage(url)
    store = ConfigStore(handle.session_factory)
    assert store.get("alpha") == "1"
    handle.close()


def test_restore_refuses_corrupted_backup(tmp_path: Path) -> None:
    db_path, manager, _url = _seeded(tmp_path)
    record = manager.create_backup(db_path, label="corrupt-me")
    record.path.write_bytes(b"corrupted")
    assert manager.verify(record) is False
    with pytest.raises(BackupError) as exc_info:
        manager.restore(record, target_db_path=db_path)
    assert exc_info.value.code is ErrorCode.BACKUP_VERIFY_FAILED


def test_backup_of_missing_database_raises(tmp_path: Path) -> None:
    manager = BackupManager(tmp_path / "backups")
    with pytest.raises(BackupError) as exc_info:
        manager.create_backup(tmp_path / "missing.sqlite3")
    assert exc_info.value.code is ErrorCode.BACKUP_FAILED


def test_backup_manifest_persisted(tmp_path: Path) -> None:
    db_path, manager, _url = _seeded(tmp_path)
    record = manager.create_backup(db_path, label="manifest")
    records = manager.list_records()
    assert any(r.backup_id == record.backup_id and r.label == "manifest" for r in records)
