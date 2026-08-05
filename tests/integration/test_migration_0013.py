"""S13 migration tests: 0013 upgrade, downgrade, roundtrip, backup."""

from __future__ import annotations

from pathlib import Path

from aes_storage.backup import BackupManager
from aes_storage.engine import build_sqlite_url, create_engine
from aes_storage.migrate import HEAD_REVISION, current_revision, downgrade_to_base, upgrade_to_head
from sqlalchemy import inspect

S13_TABLES = [
    "product_installations", "product_runtime_instances", "product_setup_runs",
    "product_health_checks", "product_operations", "product_operation_events",
    "product_settings", "secret_references", "backup_plans", "backup_records",
    "backup_files", "restore_plans", "restore_runs", "release_manifests",
    "release_artifacts", "release_signatures", "compatibility_manifests",
    "update_channels", "update_checks", "update_plans", "update_downloads",
    "update_runs", "update_rollbacks", "installation_manifests", "uninstall_runs",
    "support_bundles", "product_diagnostics", "web_sessions", "security_events",
]


def test_upgrade_creates_all_s13_tables(tmp_path: Path) -> None:
    url = build_sqlite_url(tmp_path / "mig.sqlite3")
    upgrade_to_head(url)
    inspector = inspect(create_engine(url))
    for table in S13_TABLES:
        assert inspector.has_table(table), f"missing table {table}"
    assert len(S13_TABLES) == 29
    assert inspector.has_table("project_intents"), "S12 tables must remain"
    assert inspector.has_table("mcp_server_versions"), "S11 tables must remain"
    assert current_revision(url) == HEAD_REVISION


def test_downgrade_to_0012_drops_s13_keeps_s12(tmp_path: Path) -> None:
    url = build_sqlite_url(tmp_path / "mig.sqlite3")
    upgrade_to_head(url)
    downgrade_to_base(url, revision="0012")
    assert current_revision(url) == "0012"
    inspector = inspect(create_engine(url))
    for table in S13_TABLES:
        assert not inspector.has_table(table), f"table {table} must be dropped"
    assert inspector.has_table("project_intents")
    assert inspector.has_table("migration_plans")


def test_downgrade_and_reupgrade_roundtrip(tmp_path: Path) -> None:
    url = build_sqlite_url(tmp_path / "mig.sqlite3")
    upgrade_to_head(url)
    downgrade_to_base(url)
    assert current_revision(url) is None
    inspector = inspect(create_engine(url))
    for table in S13_TABLES + ["storage_metadata", "product_installations"]:
        assert not inspector.has_table(table)
    upgrade_to_head(url)
    assert current_revision(url) == HEAD_REVISION
    assert inspect(create_engine(url)).has_table("backup_records")


def test_migration_backup_before_upgrade(tmp_path: Path) -> None:
    db_path = tmp_path / "mig.sqlite3"
    url = build_sqlite_url(db_path)
    upgrade_to_head(url, revision="0012")
    manager = BackupManager(tmp_path / "backups")
    record = manager.create_backup(db_path, label="pre-s13")
    assert manager.verify(record) is True
    upgrade_to_head(url)
    assert current_revision(url) == HEAD_REVISION


def test_0001_to_0013_continuous_upgrade(tmp_path: Path) -> None:
    url = build_sqlite_url(tmp_path / "fresh.sqlite3")
    upgrade_to_head(url)
    assert current_revision(url) == HEAD_REVISION
    inspector = inspect(create_engine(url))
    for table in ("storage_metadata", "source_definitions", "knowledge_atoms", "experiment_runs",
                  "standard_rules", "search_index_snapshots", "projects", "evaluation_runs",
                  "workflow_definitions", "skill_artifacts", "mcp_server_versions",
                  "installed_integrations", "migration_plans", "backup_records"):
        assert inspector.has_table(table), f"missing table {table}"
