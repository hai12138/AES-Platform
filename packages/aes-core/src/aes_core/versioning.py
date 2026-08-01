"""Version constants and compatibility checks."""

from __future__ import annotations

from dataclasses import dataclass

from aes_core.errors import StorageVersionError

AES_LAB_VERSION = "0.1.0"
STORAGE_SCHEMA_VERSION = 1
MIN_SUPPORTED_STORAGE_SCHEMA_VERSION = 1


@dataclass(frozen=True)
class VersionCompatibility:
    current: int
    min_supported: int

    def check(self, actual: int) -> bool:
        if actual < self.min_supported:
            raise StorageVersionError(
                f"storage schema version {actual} is older than the minimum supported version "
                f"{self.min_supported}; run migrations to upgrade",
                actual=actual,
                current=self.current,
                min_supported=self.min_supported,
            )
        if actual > self.current:
            raise StorageVersionError(
                f"storage schema version {actual} is newer than this build supports "
                f"({self.current}); downgrade the application or restore a compatible backup",
                actual=actual,
                current=self.current,
                min_supported=self.min_supported,
            )
        return True


DEFAULT_STORAGE_COMPATIBILITY = VersionCompatibility(
    current=STORAGE_SCHEMA_VERSION,
    min_supported=MIN_SUPPORTED_STORAGE_SCHEMA_VERSION,
)


def check_storage_compatibility(
    actual: int,
    *,
    current: int = STORAGE_SCHEMA_VERSION,
    min_supported: int = MIN_SUPPORTED_STORAGE_SCHEMA_VERSION,
) -> bool:
    return VersionCompatibility(current=current, min_supported=min_supported).check(actual)
