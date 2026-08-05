"""S9 migration tests: 0009 upgrade, downgrade, roundtrip, backup."""

from __future__ import annotations

from pathlib import Path

from aes_storage.backup import BackupManager
from aes_storage.engine import build_sqlite_url, create_engine
from aes_storage.migrate import HEAD_REVISION, current_revision, downgrade_to_base, upgrade_to_head
from sqlalchemy import inspect

S9_TABLES = [
    "evaluation_datasets",
    "evaluation_dataset_versions",
    "evaluation_cases",
    "evaluation_case_expectations",
    "runtime_configurations",
    "runtime_adapter_registry",
    "evaluation_approvals",
    "evaluation_environments",
    "evaluation_runs",
    "evaluation_case_runs",
    "evaluation_trace_events",
    "evaluation_tool_calls",
    "evaluation_retrieval_events",
    "evaluation_state_snapshots",
    "evaluation_metrics",
    "evaluation_scores",
    "evaluation_gates",
    "evaluation_gate_results",
    "semantic_reviews",
    "runtime_findings",
    "evaluation_artifacts",
    "evaluation_reports",
    "evaluation_comparisons",
    "evaluation_diagnostics",
]


def test_upgrade_creates_s9_tables(tmp_path: Path) -> None:
    url = build_sqlite_url(tmp_path / "mig.sqlite3")
    upgrade_to_head(url)
    inspector = inspect(create_engine(url))
    for table in S9_TABLES:
        assert inspector.has_table(table), f"missing table {table}"
    assert inspector.has_table("audits"), "S8 tables must remain"
    assert inspector.has_table("search_documents"), "S7 tables must remain"
    assert current_revision(url) == HEAD_REVISION


def test_downgrade_to_0008_keeps_s8_and_drops_s9(tmp_path: Path) -> None:
    url = build_sqlite_url(tmp_path / "mig.sqlite3")
    upgrade_to_head(url)
    downgrade_to_base(url, revision="0008")
    assert current_revision(url) == "0008"
    inspector = inspect(create_engine(url))
    for table in S9_TABLES:
        assert not inspector.has_table(table), f"table {table} must be dropped"
    assert inspector.has_table("audits")
    assert inspector.has_table("projects")


def test_downgrade_and_reupgrade_roundtrip(tmp_path: Path) -> None:
    url = build_sqlite_url(tmp_path / "mig.sqlite3")
    upgrade_to_head(url)
    downgrade_to_base(url)
    assert current_revision(url) is None
    inspector = inspect(create_engine(url))
    for table in S9_TABLES + ["storage_metadata", "source_definitions"]:
        assert not inspector.has_table(table)
    upgrade_to_head(url)
    assert current_revision(url) == HEAD_REVISION
    assert inspect(create_engine(url)).has_table("evaluation_runs")


def test_migration_backup(tmp_path: Path) -> None:
    db_path = tmp_path / "mig.sqlite3"
    url = build_sqlite_url(db_path)
    upgrade_to_head(url)
    manager = BackupManager(tmp_path / "backups")
    record = manager.create_backup(db_path, label="s9-migration")
    assert manager.verify(record) is True
