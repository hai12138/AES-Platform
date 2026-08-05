"""S5 migration tests: 0005 upgrade, downgrade, roundtrip, backup."""

from __future__ import annotations

from pathlib import Path

from aes_storage.backup import BackupManager
from aes_storage.engine import build_sqlite_url, create_engine
from aes_storage.migrate import HEAD_REVISION, current_revision, downgrade_to_base, upgrade_to_head
from sqlalchemy import inspect

S5_TABLES = [
    "experiment_candidates",
    "experiments",
    "experiment_versions",
    "experiment_sources",
    "experiment_dependencies",
    "experiment_external_repositories",
    "experiment_reviews",
    "experiment_approvals",
    "experiment_environments",
    "experiment_runs",
    "experiment_metrics",
    "experiment_gates",
    "experiment_gate_results",
    "experiment_artifacts",
    "experiment_results",
    "experiment_diagnostics",
    "runner_registry",
]


def test_upgrade_creates_s5_tables(tmp_path: Path) -> None:
    url = build_sqlite_url(tmp_path / "mig.sqlite3")
    upgrade_to_head(url)
    inspector = inspect(create_engine(url))
    for table in S5_TABLES:
        assert inspector.has_table(table), f"missing table {table}"
    assert inspector.has_table("knowledge_atoms"), "S4 tables must remain"
    assert inspector.has_table("source_blocks"), "S3 tables must remain"
    assert current_revision(url) == HEAD_REVISION


def test_downgrade_to_0004_keeps_s4_and_drops_s5(tmp_path: Path) -> None:
    url = build_sqlite_url(tmp_path / "mig.sqlite3")
    upgrade_to_head(url)
    downgrade_to_base(url, revision="0004")
    assert current_revision(url) == "0004"
    inspector = inspect(create_engine(url))
    for table in S5_TABLES:
        assert not inspector.has_table(table), f"table {table} must be dropped"
    assert inspector.has_table("evidence_nodes")
    assert inspector.has_table("knowledge_atoms")


def test_downgrade_and_reupgrade_roundtrip(tmp_path: Path) -> None:
    url = build_sqlite_url(tmp_path / "mig.sqlite3")
    upgrade_to_head(url)
    downgrade_to_base(url)
    assert current_revision(url) is None
    inspector = inspect(create_engine(url))
    for table in S5_TABLES + ["storage_metadata", "source_definitions"]:
        assert not inspector.has_table(table)
    upgrade_to_head(url)
    assert current_revision(url) == HEAD_REVISION


def test_upgrade_is_idempotent(tmp_path: Path) -> None:
    url = build_sqlite_url(tmp_path / "mig.sqlite3")
    upgrade_to_head(url)
    upgrade_to_head(url)
    assert current_revision(url) == HEAD_REVISION


def test_upgrade_backs_up_existing_database_before_s5_migration(tmp_path: Path) -> None:
    url = build_sqlite_url(tmp_path / "mig.sqlite3")
    upgrade_to_head(url)
    downgrade_to_base(url, revision="0004")
    upgrade_to_head(url)
    manager = BackupManager(tmp_path / "backups")
    records = manager.list_records()
    assert records, "S5 migration must back up the pre-migration database"
    assert manager.verify(records[-1]) is True
    assert current_revision(url) == HEAD_REVISION
