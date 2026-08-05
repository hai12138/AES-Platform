"""S12 migration tests: 0012 upgrade, downgrade, roundtrip, backup."""

from __future__ import annotations

from pathlib import Path

from aes_storage.backup import BackupManager
from aes_storage.engine import build_sqlite_url, create_engine
from aes_storage.migrate import HEAD_REVISION, current_revision, downgrade_to_base, upgrade_to_head
from sqlalchemy import inspect

S12_TABLES = [
    "project_intents", "project_intent_versions", "project_blueprints",
    "project_blueprint_versions", "project_architecture_decisions",
    "project_template_registry", "project_template_versions",
    "project_generation_plans", "project_generation_runs", "project_baselines",
    "project_gap_matrices", "project_gaps", "migration_plans",
    "migration_plan_versions", "migration_stages", "migration_stage_dependencies",
    "migration_stage_approvals", "migration_worktrees", "migration_change_sets",
    "migration_changes", "migration_executor_runs", "migration_test_plans",
    "migration_test_runs", "migration_gate_results", "migration_stage_results",
    "migration_comparisons", "migration_rollbacks", "migration_commits",
    "project_acceptance_runs", "project_lock_versions", "experience_candidates",
    "project_migration_diagnostics",
]


def test_upgrade_creates_all_s12_tables(tmp_path: Path) -> None:
    url = build_sqlite_url(tmp_path / "mig.sqlite3")
    upgrade_to_head(url)
    inspector = inspect(create_engine(url))
    for table in S12_TABLES:
        assert inspector.has_table(table), f"missing table {table}"
    assert len(S12_TABLES) == 32
    assert inspector.has_table("mcp_server_versions"), "S11 tables must remain"
    assert inspector.has_table("workflow_definitions"), "S10 tables must remain"
    assert current_revision(url) == HEAD_REVISION


def test_downgrade_to_0011_drops_s12_keeps_s11(tmp_path: Path) -> None:
    url = build_sqlite_url(tmp_path / "mig.sqlite3")
    upgrade_to_head(url)
    downgrade_to_base(url, revision="0011")
    assert current_revision(url) == "0011"
    inspector = inspect(create_engine(url))
    for table in S12_TABLES:
        assert not inspector.has_table(table), f"table {table} must be dropped"
    assert inspector.has_table("mcp_server_versions")
    assert inspector.has_table("installed_integrations")


def test_downgrade_and_reupgrade_roundtrip(tmp_path: Path) -> None:
    url = build_sqlite_url(tmp_path / "mig.sqlite3")
    upgrade_to_head(url)
    downgrade_to_base(url)
    assert current_revision(url) is None
    inspector = inspect(create_engine(url))
    for table in S12_TABLES + ["storage_metadata", "project_intents"]:
        assert not inspector.has_table(table)
    upgrade_to_head(url)
    assert current_revision(url) == HEAD_REVISION
    assert inspect(create_engine(url)).has_table("migration_plans")


def test_migration_backup_before_upgrade(tmp_path: Path) -> None:
    db_path = tmp_path / "mig.sqlite3"
    url = build_sqlite_url(db_path)
    upgrade_to_head(url, revision="0011")
    manager = BackupManager(tmp_path / "backups")
    record = manager.create_backup(db_path, label="pre-s12")
    assert manager.verify(record) is True
    upgrade_to_head(url)
    assert current_revision(url) == HEAD_REVISION
