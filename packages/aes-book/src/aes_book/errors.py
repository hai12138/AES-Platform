"""aes-book error types built on the aes-core error model."""

from __future__ import annotations

from typing import Any

from aes_core.errors import (
    DiffError as CoreDiffError,
    GitError as CoreGitError,
    LicenseError as CoreLicenseError,
    MirrorError as CoreMirrorError,
    SnapshotError as CoreSnapshotError,
    SourceError as CoreSourceError,
    SourceUnsupportedError as CoreSourceUnsupportedError,
    SourceUrlError as CoreSourceUrlError,
    SyncError as CoreSyncError,
)
from aes_core.errors import ErrorCode, ReviewRequiredError

SourceError = CoreSourceError
SourceUrlError = CoreSourceUrlError
SourceUnsupportedError = CoreSourceUnsupportedError
GitError = CoreGitError
SnapshotError = CoreSnapshotError
SyncError = CoreSyncError
MirrorError = CoreMirrorError
DiffError = CoreDiffError
LicenseError = CoreLicenseError


class LicenseReviewRequiredError(ReviewRequiredError):
    """Raised when packaging/redistribution is attempted with an unknown license."""

    def __init__(
        self,
        message: str,
        *,
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message, details=details)


__all__ = [
    "SourceError",
    "SourceUrlError",
    "SourceUnsupportedError",
    "GitError",
    "SnapshotError",
    "SyncError",
    "MirrorError",
    "DiffError",
    "LicenseError",
    "LicenseReviewRequiredError",
    "ErrorCode",
]
