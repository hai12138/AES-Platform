"""Unit tests for storage version compatibility."""

from __future__ import annotations

import pytest

from aes_core.errors import ErrorCode, StorageVersionError
from aes_core.versioning import (
    MIN_SUPPORTED_STORAGE_SCHEMA_VERSION,
    STORAGE_SCHEMA_VERSION,
    VersionCompatibility,
    check_storage_compatibility,
)


def test_current_version_accepted() -> None:
    assert check_storage_compatibility(STORAGE_SCHEMA_VERSION) is True
    assert check_storage_compatibility(MIN_SUPPORTED_STORAGE_SCHEMA_VERSION) is True


def test_too_old_requires_upgrade() -> None:
    with pytest.raises(StorageVersionError) as exc_info:
        check_storage_compatibility(0)
    assert exc_info.value.code is ErrorCode.STORAGE_VERSION
    assert "upgrade" in exc_info.value.message


def test_too_new_requires_downgrade() -> None:
    with pytest.raises(StorageVersionError) as exc_info:
        check_storage_compatibility(STORAGE_SCHEMA_VERSION + 1)
    assert "newer" in exc_info.value.message


def test_custom_compatibility_range() -> None:
    compat = VersionCompatibility(current=5, min_supported=3)
    assert compat.check(3) is True
    assert compat.check(5) is True
    with pytest.raises(StorageVersionError):
        compat.check(2)
    with pytest.raises(StorageVersionError):
        compat.check(6)
