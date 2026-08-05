"""S13 E3 migration tests: 0015 upgrade, downgrade, roundtrip, backup.

The E3 domain tables (agent hosts / providers / profiles / execution profiles /
tasks) are brand-neutral (spec 9): no table or column references a specific
host or provider.
"""

from __future__ import annotations

from pathlib import Path

from aes_storage.backup import BackupManager
from aes_storage.engine import build_sqlite_url, create_engine
from aes_storage.migrate import HEAD_REVISION, current_revision, downgrade_to_base, upgrade_to_head
from sqlalchemy import inspect

E3_TABLES = [
    "agent_hosts",
    "agent_host_configurations",
    "model_providers",
    "model_provider_configurations",
    "provider_profiles",
    "execution_profiles",
    "tasks",
    "task_plans",
    "task_runs",
    "task_events",
    "task_artifacts",
    "task_test_results",
    "task_reviews",
    "task_decisions",
]


def test_upgrade_creates_all_e3_tables(tmp_path: Path) -> None:
    url = build_sqlite_url(tmp_path / "mig.sqlite3")
    upgrade_to_head(url)
    inspector = inspect(create_engine(url))
    for table in E3_TABLES:
        assert inspector.has_table(table), f"missing table {table}"
    assert current_revision(url) == HEAD_REVISION
    # S13 product tables and earlier stages must remain.
    assert inspector.has_table("backup_records"), "S13 tables must remain"
    assert inspector.has_table("migration_plans"), "S12 tables must remain"


def test_downgrade_to_0014_drops_e3_keeps_product(tmp_path: Path) -> None:
    url = build_sqlite_url(tmp_path / "mig.sqlite3")
    upgrade_to_head(url)
    downgrade_to_base(url, revision="0014")
    assert current_revision(url) == "0014"
    inspector = inspect(create_engine(url))
    for table in E3_TABLES:
        assert not inspector.has_table(table), f"table {table} must be dropped"
    assert inspector.has_table("backup_records"), "S13 tables must remain"
    assert inspector.has_table("project_intents"), "S12 tables must remain"


def test_downgrade_and_reupgrade_roundtrip(tmp_path: Path) -> None:
    url = build_sqlite_url(tmp_path / "mig.sqlite3")
    upgrade_to_head(url)
    downgrade_to_base(url)
    assert current_revision(url) is None
    inspector = inspect(create_engine(url))
    for table in E3_TABLES + ["storage_metadata", "tasks"]:
        assert not inspector.has_table(table)
    upgrade_to_head(url)
    assert current_revision(url) == HEAD_REVISION
    assert inspect(create_engine(url)).has_table("task_reviews")


def test_migration_backup_before_upgrade(tmp_path: Path) -> None:
    db_path = tmp_path / "mig.sqlite3"
    url = build_sqlite_url(db_path)
    upgrade_to_head(url, revision="0014")
    manager = BackupManager(tmp_path / "backups")
    record = manager.create_backup(db_path, label="pre-e3")
    assert manager.verify(record) is True
    upgrade_to_head(url)
    assert current_revision(url) == HEAD_REVISION


def test_0001_to_head_continuous_upgrade(tmp_path: Path) -> None:
    url = build_sqlite_url(tmp_path / "fresh.sqlite3")
    upgrade_to_head(url)
    assert current_revision(url) == HEAD_REVISION
    inspector = inspect(create_engine(url))
    for table in ("storage_metadata", "projects", "backup_records", "migration_plans", "agent_hosts", "tasks"):
        assert inspector.has_table(table), f"missing table {table}"
