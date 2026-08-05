"""S7 migration tests: 0007 upgrade, downgrade, roundtrip, backup."""

from __future__ import annotations

from pathlib import Path

from aes_storage.backup import BackupManager
from aes_storage.engine import build_sqlite_url, create_engine
from aes_storage.migrate import HEAD_REVISION, current_revision, downgrade_to_base, upgrade_to_head
from sqlalchemy import inspect

S7_TABLES = [
    "search_documents",
    "search_document_sources",
    "search_projections",
    "search_index_snapshots",
    "search_index_members",
    "sparse_index_metadata",
    "dense_index_metadata",
    "retrieval_configs",
    "search_runs",
    "search_results",
    "search_citations",
    "retrieval_datasets",
    "retrieval_cases",
    "retrieval_relevance_labels",
    "retrieval_eval_runs",
    "retrieval_metrics",
    "retrieval_diagnostics",
]


def test_upgrade_creates_s7_tables(tmp_path: Path) -> None:
    url = build_sqlite_url(tmp_path / "mig.sqlite3")
    upgrade_to_head(url)
    inspector = inspect(create_engine(url))
    for table in S7_TABLES:
        assert inspector.has_table(table), f"missing table {table}"
    assert inspector.has_table("standard_rules"), "S6 tables must remain"
    assert inspector.has_table("knowledge_atoms"), "S4 tables must remain"
    assert current_revision(url) == HEAD_REVISION


def test_downgrade_to_0006_keeps_s6_and_drops_s7(tmp_path: Path) -> None:
    url = build_sqlite_url(tmp_path / "mig.sqlite3")
    upgrade_to_head(url)
    downgrade_to_base(url, revision="0006")
    assert current_revision(url) == "0006"
    inspector = inspect(create_engine(url))
    for table in S7_TABLES:
        assert not inspector.has_table(table), f"table {table} must be dropped"
    assert inspector.has_table("standard_rules")
    assert inspector.has_table("evidence_nodes")


def test_downgrade_and_reupgrade_roundtrip(tmp_path: Path) -> None:
    url = build_sqlite_url(tmp_path / "mig.sqlite3")
    upgrade_to_head(url)
    downgrade_to_base(url)
    assert current_revision(url) is None
    inspector = inspect(create_engine(url))
    for table in S7_TABLES + ["storage_metadata", "source_definitions"]:
        assert not inspector.has_table(table)
    upgrade_to_head(url)
    assert current_revision(url) == HEAD_REVISION
    inspector = inspect(create_engine(url))
    assert inspector.has_table("search_documents")
    assert inspector.has_table("standard_rules")


def test_migration_backup_before_upgrade(tmp_path: Path) -> None:
    db_path = tmp_path / "mig.sqlite3"
    url = build_sqlite_url(db_path)
    upgrade_to_head(url)
    manager = BackupManager(tmp_path / "backups")
    backup = manager.create_backup(db_path, label="s7-migration")
    assert manager.verify(backup) is True
