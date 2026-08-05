"""S3 migration tests: 0003 upgrade, downgrade, roundtrip, backup."""

from __future__ import annotations

from pathlib import Path

from aes_storage.backup import BackupManager
from aes_storage.engine import build_sqlite_url, create_engine
from aes_storage.migrate import HEAD_REVISION, current_revision, downgrade_to_base, upgrade_to_head
from sqlalchemy import inspect

S3_TABLES = [
    "compile_runs",
    "source_documents",
    "source_blocks",
    "source_block_edges",
    "source_block_annotations",
    "source_resources",
    "compile_diagnostics",
    "block_identity_mappings",
]


def test_upgrade_creates_s3_tables(tmp_path: Path) -> None:
    url = build_sqlite_url(tmp_path / "mig.sqlite3")
    upgrade_to_head(url)
    inspector = inspect(create_engine(url))
    for table in S3_TABLES:
        assert inspector.has_table(table), f"missing table {table}"
    assert inspector.has_table("source_snapshots"), "S2 tables must remain"
    assert current_revision(url) == HEAD_REVISION


def test_downgrade_to_0002_keeps_s2_and_drops_s3(tmp_path: Path) -> None:
    url = build_sqlite_url(tmp_path / "mig.sqlite3")
    upgrade_to_head(url)
    downgrade_to_base(url, revision="0002")
    assert current_revision(url) == "0002"
    inspector = inspect(create_engine(url))
    for table in S3_TABLES:
        assert not inspector.has_table(table), f"table {table} must be dropped"
    assert inspector.has_table("source_definitions")


def test_downgrade_and_reupgrade_roundtrip(tmp_path: Path) -> None:
    url = build_sqlite_url(tmp_path / "mig.sqlite3")
    upgrade_to_head(url)
    downgrade_to_base(url)
    assert current_revision(url) is None
    inspector = inspect(create_engine(url))
    for table in S3_TABLES + ["source_definitions", "storage_metadata"]:
        assert not inspector.has_table(table)
    upgrade_to_head(url)
    assert current_revision(url) == HEAD_REVISION


def test_upgrade_backs_up_existing_database_before_s3_migration(tmp_path: Path) -> None:
    url = build_sqlite_url(tmp_path / "mig.sqlite3")
    upgrade_to_head(url)
    downgrade_to_base(url, revision="0002")
    upgrade_to_head(url)
    manager = BackupManager(tmp_path / "backups")
    records = manager.list_records()
    assert records, "S3 migration must back up the pre-migration database"
    assert manager.verify(records[-1]) is True
    assert current_revision(url) == HEAD_REVISION
