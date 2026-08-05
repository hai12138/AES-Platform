"""S10 migration tests: 0010 upgrade, downgrade, roundtrip, backup."""

from __future__ import annotations

from pathlib import Path

from aes_storage.backup import BackupManager
from aes_storage.engine import build_sqlite_url, create_engine
from aes_storage.migrate import HEAD_REVISION, current_revision, downgrade_to_base, upgrade_to_head
from sqlalchemy import inspect

S10_TABLES = [
    "workflow_definitions",
    "workflow_versions",
    "workflow_steps",
    "workflow_step_dependencies",
    "workflow_capability_requirements",
    "workflow_standard_dependencies",
    "workflow_knowledge_dependencies",
    "workflow_reviews",
    "workflow_diagnostics",
    "skill_sources",
    "skill_source_versions",
    "skill_workflow_bindings",
    "skill_resources",
    "skill_scripts",
    "skill_builds",
    "skill_artifacts",
    "skill_artifact_files",
    "skill_releases",
    "skill_eval_datasets",
    "skill_eval_cases",
    "skill_eval_runs",
    "skill_eval_case_results",
    "skill_eval_metrics",
    "skill_eval_artifacts",
    "skill_impact_reports",
    "skill_compiler_runs",
    "capability_registry",
]


def test_upgrade_creates_s10_tables(tmp_path: Path) -> None:
    url = build_sqlite_url(tmp_path / "mig.sqlite3")
    upgrade_to_head(url)
    inspector = inspect(create_engine(url))
    for table in S10_TABLES:
        assert inspector.has_table(table), f"missing table {table}"
    assert inspector.has_table("evaluation_runs"), "S9 tables must remain"
    assert inspector.has_table("audits"), "S8 tables must remain"
    assert current_revision(url) == HEAD_REVISION


def test_downgrade_to_0009_keeps_s9_and_drops_s10(tmp_path: Path) -> None:
    url = build_sqlite_url(tmp_path / "mig.sqlite3")
    upgrade_to_head(url)
    downgrade_to_base(url, revision="0009")
    assert current_revision(url) == "0009"
    inspector = inspect(create_engine(url))
    for table in S10_TABLES:
        assert not inspector.has_table(table), f"table {table} must be dropped"
    assert inspector.has_table("evaluation_runs")
    assert inspector.has_table("projects")


def test_downgrade_and_reupgrade_roundtrip(tmp_path: Path) -> None:
    url = build_sqlite_url(tmp_path / "mig.sqlite3")
    upgrade_to_head(url)
    downgrade_to_base(url)
    assert current_revision(url) is None
    inspector = inspect(create_engine(url))
    for table in S10_TABLES + ["storage_metadata", "source_definitions"]:
        assert not inspector.has_table(table)
    upgrade_to_head(url)
    assert current_revision(url) == HEAD_REVISION
    assert inspect(create_engine(url)).has_table("skill_artifacts")


def test_migration_backup(tmp_path: Path) -> None:
    db_path = tmp_path / "mig.sqlite3"
    url = build_sqlite_url(db_path)
    upgrade_to_head(url)
    manager = BackupManager(tmp_path / "backups")
    record = manager.create_backup(db_path, label="s10-migration")
    assert manager.verify(record) is True
