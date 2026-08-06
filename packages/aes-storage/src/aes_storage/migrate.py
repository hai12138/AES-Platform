"""Alembic migration helpers."""

from __future__ import annotations

from pathlib import Path

from alembic import command
from alembic.config import Config
from alembic.runtime.migration import MigrationContext
from sqlalchemy import create_engine

from aes_core.errors import BackupError, ErrorCode, MigrationError
from aes_storage.backup import BackupManager
from aes_storage.engine import ensure_storage_parent

MIGRATIONS_DIR = Path(__file__).parent / "migrations"

# Current schema head revision. Bumped by each new stage migration
# (0014 = S13 E2, 0015 = S13 E3, 0016 = S13 usability repair,
#  0017 = S13 agent governance, 0018 = S13 reliable delivery,
#  0019 = S13 config & runtime repair, 0020 = S13 execution control).
HEAD_REVISION = "0020"


def _make_config(url: str) -> Config:
    config = Config()
    config.set_main_option("script_location", str(MIGRATIONS_DIR))
    config.set_main_option("sqlalchemy.url", url)
    config.attributes["sqlite_url"] = url
    return config


def _backup_before_migration(url: str, backup_root: str | Path | None) -> None:
    """Back up an existing SQLite file before a migration mutates it.

    A brand-new database (no file yet) has nothing to protect and is skipped.
    If the file exists and the backup fails, the migration is blocked: without a
    backup the pre-migration state could not be restored on failure.
    """
    if not url.startswith("sqlite:///"):
        return
    database = url[len("sqlite:///") :]
    if database == ":memory:":
        return
    db_path = Path(database)
    if not db_path.exists():
        return
    manager = BackupManager(backup_root or db_path.parent / "backups")
    manager.create_backup(db_path, label="pre-migration")


def upgrade_to_head(
    url: str,
    *,
    revision: str = "head",
    backup: bool = True,
    backup_root: str | Path | None = None,
) -> None:
    """Upgrade the database to `revision`, backing up the existing file first."""
    ensure_storage_parent(url)
    if backup:
        _backup_before_migration(url, backup_root)
    try:
        command.upgrade(_make_config(url), revision)
    except Exception as exc:
        raise MigrationError(
            ErrorCode.MIGRATION_FAILED,
            f"migration upgrade to {revision!r} failed: {exc}",
            details={"revision": revision},
            cause=exc,
        ) from exc


def downgrade_to_base(
    url: str,
    *,
    revision: str = "base",
    backup: bool = True,
    backup_root: str | Path | None = None,
) -> None:
    """Downgrade the database to `revision`, backing up the existing file first."""
    ensure_storage_parent(url)
    if backup:
        _backup_before_migration(url, backup_root)
    try:
        command.downgrade(_make_config(url), revision)
    except Exception as exc:
        raise MigrationError(
            ErrorCode.MIGRATION_FAILED,
            f"migration downgrade to {revision!r} failed: {exc}",
            details={"revision": revision},
            cause=exc,
        ) from exc


def current_revision(url: str) -> str | None:
    engine = create_engine(url)
    try:
        with engine.connect() as connection:
            return MigrationContext.configure(connection).get_current_revision()
    finally:
        engine.dispose()
