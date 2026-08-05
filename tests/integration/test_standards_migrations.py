"""S6 migration tests: 0006 upgrade, downgrade, roundtrip, backup."""

from __future__ import annotations

from pathlib import Path

from aes_storage.backup import BackupManager
from aes_storage.engine import build_sqlite_url, create_engine
from aes_storage.migrate import HEAD_REVISION, current_revision, downgrade_to_base, upgrade_to_head
from sqlalchemy import inspect

S6_TABLES = [
    "rule_candidates",
    "rule_candidate_versions",
    "rule_candidate_sources",
    "evidence_assessments",
    "standard_rules",
    "standard_rule_versions",
    "rule_verification_specs",
    "rule_parameters",
    "rule_dependencies",
    "rule_conflicts",
    "rule_reviews",
    "profiles",
    "profile_versions",
    "profile_rules",
    "profile_parameters",
    "standard_releases",
    "standard_snapshots",
    "standard_snapshot_rules",
    "standard_exceptions",
    "standard_migrations",
    "governance_diagnostics",
    "standards_compiler_runs",
]


def test_upgrade_creates_s6_tables(tmp_path: Path) -> None:
    url = build_sqlite_url(tmp_path / "mig.sqlite3")
    upgrade_to_head(url)
    inspector = inspect(create_engine(url))
    for table in S6_TABLES:
        assert inspector.has_table(table), f"missing table {table}"
    assert inspector.has_table("experiment_runs"), "S5 tables must remain"
    assert inspector.has_table("knowledge_atoms"), "S4 tables must remain"
    assert current_revision(url) == HEAD_REVISION


def test_downgrade_to_0005_keeps_s5_and_drops_s6(tmp_path: Path) -> None:
    url = build_sqlite_url(tmp_path / "mig.sqlite3")
    upgrade_to_head(url)
    downgrade_to_base(url, revision="0005")
    assert current_revision(url) == "0005"
    inspector = inspect(create_engine(url))
    for table in S6_TABLES:
        assert not inspector.has_table(table), f"table {table} must be dropped"
    assert inspector.has_table("experiment_runs")
    assert inspector.has_table("evidence_nodes")


def test_downgrade_and_reupgrade_roundtrip(tmp_path: Path) -> None:
    url = build_sqlite_url(tmp_path / "mig.sqlite3")
    upgrade_to_head(url)
    downgrade_to_base(url)
    assert current_revision(url) is None
    inspector = inspect(create_engine(url))
    for table in S6_TABLES + ["storage_metadata", "source_definitions"]:
        assert not inspector.has_table(table)
    upgrade_to_head(url)
    assert current_revision(url) == HEAD_REVISION


def test_upgrade_is_idempotent(tmp_path: Path) -> None:
    url = build_sqlite_url(tmp_path / "mig.sqlite3")
    upgrade_to_head(url)
    upgrade_to_head(url)
    assert current_revision(url) == HEAD_REVISION


def test_upgrade_backs_up_existing_database_before_s6_migration(tmp_path: Path) -> None:
    url = build_sqlite_url(tmp_path / "mig.sqlite3")
    upgrade_to_head(url)
    downgrade_to_base(url, revision="0005")
    upgrade_to_head(url)
    manager = BackupManager(tmp_path / "backups")
    records = manager.list_records()
    assert records, "S6 migration must back up the pre-migration database"
    assert manager.verify(records[-1]) is True
    assert current_revision(url) == HEAD_REVISION
