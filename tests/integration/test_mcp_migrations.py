"""S11 migration tests: 0011 upgrade, downgrade, roundtrip, backup."""

from __future__ import annotations

from pathlib import Path

from aes_storage.backup import BackupManager
from aes_storage.engine import build_sqlite_url, create_engine
from aes_storage.migrate import HEAD_REVISION, current_revision, downgrade_to_base, upgrade_to_head
from sqlalchemy import inspect

S11_MCP_TABLES = [
    "mcp_server_versions",
    "mcp_protocol_capabilities",
    "mcp_tool_registry",
    "mcp_resource_registry",
    "mcp_prompt_registry",
    "mcp_invocations",
    "mcp_operation_handles",
    "mcp_authorization_decisions",
    "mcp_diagnostics",
]

S11_HOST_TABLES = [
    "host_products",
    "host_surfaces",
    "host_installations",
    "host_detection_runs",
    "host_capability_snapshots",
    "adapter_registry",
    "adapter_versions",
    "host_artifact_builds",
    "host_artifacts",
    "host_artifact_files",
    "integration_plans",
    "integration_approvals",
    "installed_integrations",
    "integration_files",
    "integration_managed_blocks",
    "integration_verification_runs",
    "integration_verification_results",
    "integration_backups",
    "integration_conflicts",
    "integration_upgrades",
    "integration_uninstalls",
    "host_eval_runs",
    "host_eval_results",
]

S11_TABLES = S11_MCP_TABLES + S11_HOST_TABLES


def test_upgrade_creates_all_s11_tables(tmp_path: Path) -> None:
    url = build_sqlite_url(tmp_path / "mig.sqlite3")
    upgrade_to_head(url)
    inspector = inspect(create_engine(url))
    for table in S11_TABLES:
        assert inspector.has_table(table), f"missing table {table}"
    assert len(S11_TABLES) == 32
    assert inspector.has_table("workflow_definitions"), "S10 tables must remain"
    assert inspector.has_table("evaluation_runs"), "S9 tables must remain"
    assert current_revision(url) == HEAD_REVISION


def test_downgrade_to_0010_drops_s11_keeps_s10(tmp_path: Path) -> None:
    url = build_sqlite_url(tmp_path / "mig.sqlite3")
    upgrade_to_head(url)
    downgrade_to_base(url, revision="0010")
    assert current_revision(url) == "0010"
    inspector = inspect(create_engine(url))
    for table in S11_TABLES:
        assert not inspector.has_table(table), f"table {table} must be dropped"
    assert inspector.has_table("workflow_definitions")
    assert inspector.has_table("audits")


def test_downgrade_and_reupgrade_roundtrip(tmp_path: Path) -> None:
    url = build_sqlite_url(tmp_path / "mig.sqlite3")
    upgrade_to_head(url)
    downgrade_to_base(url)
    assert current_revision(url) is None
    inspector = inspect(create_engine(url))
    for table in S11_TABLES + ["storage_metadata", "workflow_definitions"]:
        assert not inspector.has_table(table)
    upgrade_to_head(url)
    assert current_revision(url) == HEAD_REVISION
    assert inspect(create_engine(url)).has_table("installed_integrations")


def test_migration_backup_before_upgrade(tmp_path: Path) -> None:
    db_path = tmp_path / "mig.sqlite3"
    url = build_sqlite_url(db_path)
    upgrade_to_head(url, revision="0010")
    manager = BackupManager(tmp_path / "backups")
    record = manager.create_backup(db_path, label="pre-s11")
    assert manager.verify(record) is True
    upgrade_to_head(url)
    assert current_revision(url) == HEAD_REVISION
