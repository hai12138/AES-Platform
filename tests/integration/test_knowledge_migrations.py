"""S4 migration tests: 0004 upgrade, downgrade, roundtrip, backup."""

from __future__ import annotations

from pathlib import Path

from aes_storage.backup import BackupManager
from aes_storage.engine import build_sqlite_url, create_engine
from aes_storage.migrate import HEAD_REVISION, current_revision, downgrade_to_base, upgrade_to_head
from sqlalchemy import inspect

S4_TABLES = [
    "atomization_runs",
    "knowledge_atoms",
    "knowledge_atom_sources",
    "knowledge_atom_versions",
    "atom_review_queue",
    "atom_review_decisions",
    "evidence_nodes",
    "evidence_edges",
    "extraction_diagnostics",
    "extractor_registry",
]


def test_upgrade_creates_s4_tables(tmp_path: Path) -> None:
    url = build_sqlite_url(tmp_path / "mig.sqlite3")
    upgrade_to_head(url)
    inspector = inspect(create_engine(url))
    for table in S4_TABLES:
        assert inspector.has_table(table), f"missing table {table}"
    assert inspector.has_table("source_blocks"), "S3 tables must remain"
    assert current_revision(url) == HEAD_REVISION


def test_downgrade_to_0003_keeps_s3_and_drops_s4(tmp_path: Path) -> None:
    url = build_sqlite_url(tmp_path / "mig.sqlite3")
    upgrade_to_head(url)
    downgrade_to_base(url, revision="0003")
    assert current_revision(url) == "0003"
    inspector = inspect(create_engine(url))
    for table in S4_TABLES:
        assert not inspector.has_table(table), f"table {table} must be dropped"
    assert inspector.has_table("compile_runs")


def test_downgrade_and_reupgrade_roundtrip(tmp_path: Path) -> None:
    url = build_sqlite_url(tmp_path / "mig.sqlite3")
    upgrade_to_head(url)
    downgrade_to_base(url)
    assert current_revision(url) is None
    inspector = inspect(create_engine(url))
    for table in S4_TABLES + ["source_definitions", "storage_metadata"]:
        assert not inspector.has_table(table)
    upgrade_to_head(url)
    assert current_revision(url) == HEAD_REVISION


def test_upgrade_backs_up_existing_database_before_s4_migration(tmp_path: Path) -> None:
    url = build_sqlite_url(tmp_path / "mig.sqlite3")
    upgrade_to_head(url)
    downgrade_to_base(url, revision="0003")
    upgrade_to_head(url)
    manager = BackupManager(tmp_path / "backups")
    records = manager.list_records()
    assert records, "S4 migration must back up the pre-migration database"
    assert manager.verify(records[-1]) is True
    assert current_revision(url) == HEAD_REVISION
