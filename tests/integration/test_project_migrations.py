"""S8 migration tests: 0008 upgrade, downgrade, roundtrip, backup."""

from __future__ import annotations

from pathlib import Path

from aes_storage.backup import BackupManager
from aes_storage.engine import build_sqlite_url, create_engine
from aes_storage.migrate import HEAD_REVISION, current_revision, downgrade_to_base, upgrade_to_head
from sqlalchemy import inspect

S8_TABLES = [
    "projects",
    "project_instances",
    "project_scans",
    "project_files",
    "project_file_fingerprints",
    "detector_registry",
    "detections",
    "project_inventories",
    "project_capabilities",
    "project_capability_edges",
    "profile_recommendations",
    "project_profile_selections",
    "audits",
    "audit_rule_applicability",
    "validator_registry",
    "validator_runs",
    "findings",
    "finding_evidence",
    "audit_scores",
    "audit_reports",
    "audit_comparisons",
    "project_lock_snapshots",
    "project_diagnostics",
]


def test_upgrade_creates_s8_tables(tmp_path: Path) -> None:
    url = build_sqlite_url(tmp_path / "mig.sqlite3")
    upgrade_to_head(url)
    inspector = inspect(create_engine(url))
    for table in S8_TABLES:
        assert inspector.has_table(table), f"missing table {table}"
    assert inspector.has_table("search_documents"), "S7 tables must remain"
    assert inspector.has_table("standard_rules"), "S6 tables must remain"
    assert current_revision(url) == HEAD_REVISION


def test_downgrade_to_0007_keeps_s7_and_drops_s8(tmp_path: Path) -> None:
    url = build_sqlite_url(tmp_path / "mig.sqlite3")
    upgrade_to_head(url)
    downgrade_to_base(url, revision="0007")
    assert current_revision(url) == "0007"
    inspector = inspect(create_engine(url))
    for table in S8_TABLES:
        assert not inspector.has_table(table), f"table {table} must be dropped"
    assert inspector.has_table("search_documents")
    assert inspector.has_table("standard_rules")


def test_downgrade_and_reupgrade_roundtrip(tmp_path: Path) -> None:
    url = build_sqlite_url(tmp_path / "mig.sqlite3")
    upgrade_to_head(url)
    downgrade_to_base(url)
    assert current_revision(url) is None
    inspector = inspect(create_engine(url))
    for table in S8_TABLES + ["storage_metadata", "source_definitions"]:
        assert not inspector.has_table(table)
    upgrade_to_head(url)
    assert current_revision(url) == HEAD_REVISION
    assert inspect(create_engine(url)).has_table("audits")


def test_migration_backup(tmp_path: Path) -> None:
    db_path = tmp_path / "mig.sqlite3"
    url = build_sqlite_url(db_path)
    upgrade_to_head(url)
    manager = BackupManager(tmp_path / "backups")
    record = manager.create_backup(db_path, label="s8-migration")
    assert manager.verify(record) is True
