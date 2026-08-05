"""S2 migration tests: upgrade, downgrade, roundtrip and pre-migration backup."""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest
from sqlalchemy import inspect

from aes_storage.backup import BackupManager
from aes_storage.engine import build_sqlite_url, create_engine
from aes_storage.migrate import HEAD_REVISION, current_revision, downgrade_to_base, upgrade_to_head

S2_TABLES = [
    "source_definitions",
    "source_snapshots",
    "source_files",
    "source_sync_runs",
    "source_diffs",
    "source_diff_changes",
    "license_manifests",
    "external_references",
    "active_snapshot_pointer",
]


def test_upgrade_creates_s2_tables(tmp_path: Path) -> None:
    url = build_sqlite_url(tmp_path / "mig.sqlite3")
    upgrade_to_head(url)
    inspector = inspect(create_engine(url))
    for table in S2_TABLES:
        assert inspector.has_table(table), f"missing table {table}"
    assert inspector.has_table("storage_metadata")
    assert inspector.has_table("system_config")
    assert current_revision(url) == HEAD_REVISION


def test_upgrade_is_idempotent(tmp_path: Path) -> None:
    url = build_sqlite_url(tmp_path / "mig.sqlite3")
    upgrade_to_head(url)
    upgrade_to_head(url)
    assert current_revision(url) == HEAD_REVISION


def test_downgrade_to_0001_keeps_s1_tables_and_drops_s2(tmp_path: Path) -> None:
    url = build_sqlite_url(tmp_path / "mig.sqlite3")
    upgrade_to_head(url)
    downgrade_to_base(url, revision="0001")
    assert current_revision(url) == "0001"
    inspector = inspect(create_engine(url))
    assert inspector.has_table("storage_metadata")
    assert inspector.has_table("system_config")
    for table in S2_TABLES:
        assert not inspector.has_table(table), f"table {table} must be dropped on downgrade"


def test_downgrade_and_reupgrade_roundtrip(tmp_path: Path) -> None:
    url = build_sqlite_url(tmp_path / "mig.sqlite3")
    upgrade_to_head(url)
    downgrade_to_base(url)
    assert current_revision(url) is None
    engine = create_engine(url)
    inspector = inspect(engine)
    for table in S2_TABLES + ["storage_metadata", "system_config"]:
        assert not inspector.has_table(table)
    engine.dispose()
    upgrade_to_head(url)
    assert current_revision(url) == HEAD_REVISION


def test_upgrade_backs_up_existing_database_before_s2_migration(tmp_path: Path) -> None:
    url = build_sqlite_url(tmp_path / "mig.sqlite3")
    upgrade_to_head(url)
    downgrade_to_base(url, revision="0001")
    raw = sqlite3.connect(tmp_path / "mig.sqlite3")
    raw.execute("CREATE TABLE pre_s2_marker (k TEXT PRIMARY KEY, v TEXT)")
    raw.execute("INSERT INTO pre_s2_marker VALUES ('keep', 'me')")
    raw.commit()
    raw.close()

    upgrade_to_head(url)

    manager = BackupManager(tmp_path / "backups")
    records = manager.list_records()
    assert records, "S2 migration must back up the pre-migration database"
    assert manager.verify(records[-1]) is True
    assert current_revision(url) == HEAD_REVISION
