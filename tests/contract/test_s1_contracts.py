"""S1 public contract tests (runtime + storage foundations)."""

from __future__ import annotations

from pathlib import Path

from aes_core.config.priority import ConfigLayer, ENV_PREFIX
from aes_core.errors import ErrorCode, ReviewRequiredError
from aes_core.versioning import MIN_SUPPORTED_STORAGE_SCHEMA_VERSION, STORAGE_SCHEMA_VERSION
from aes_storage.engine import build_sqlite_url
from aes_storage.migrate import MIGRATIONS_DIR


def test_storage_schema_version_contract() -> None:
    assert STORAGE_SCHEMA_VERSION == 1
    assert MIN_SUPPORTED_STORAGE_SCHEMA_VERSION == 1
    migration_source = (MIGRATIONS_DIR / "versions" / "0001_initial.py").read_text(encoding="utf-8")
    assert "STORAGE_SCHEMA_VERSION" in migration_source
    assert "0001" in migration_source


def test_config_layer_priority_contract() -> None:
    assert ConfigLayer.DEFAULT < ConfigLayer.USER < ConfigLayer.PROJECT < ConfigLayer.ENV


def test_env_prefix_contract() -> None:
    assert ENV_PREFIX == "AES_"


def test_error_code_stability_contract() -> None:
    assert ErrorCode.REVIEW_REQUIRED.value == "review.required"
    assert ErrorCode.PATH_OUTSIDE_ROOT.value == "path.outside_root"
    assert ErrorCode.STORAGE_VERSION.value == "storage.version"
    assert ErrorCode.MIGRATION_FAILED.value == "migration.failed"
    assert ErrorCode.BACKUP_VERIFY_FAILED.value == "backup.verify_failed"


def test_review_required_distinct_contract() -> None:
    error = ReviewRequiredError("needs review")
    assert error.code is ErrorCode.REVIEW_REQUIRED
    assert error.is_review_required is True


def test_sqlite_url_contract(repo_root: Path) -> None:
    url = build_sqlite_url(repo_root / "db" / "aes.sqlite3")
    assert url.startswith("sqlite:///")
    assert "\\" not in url
