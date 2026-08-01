"""Error hierarchy for AES Lab."""

from __future__ import annotations

from typing import Any

from aes_core.errors.codes import ErrorCategory, ErrorCode, category_for


class AesError(Exception):
    """Base class for all AES Lab errors."""

    def __init__(
        self,
        code: ErrorCode | str,
        message: str,
        *,
        category: ErrorCategory | str | None = None,
        details: dict[str, Any] | None = None,
        cause: BaseException | None = None,
    ) -> None:
        self.code = ErrorCode(code)
        self.category = ErrorCategory(category) if category else category_for(self.code)
        self.details = details or {}
        self.cause = cause
        super().__init__(message)

    @property
    def message(self) -> str:
        return str(self)

    @property
    def is_review_required(self) -> bool:
        return self.code is ErrorCode.REVIEW_REQUIRED

    def to_dict(self) -> dict[str, Any]:
        return {
            "error_code": self.code.value,
            "category": self.category.value,
            "message": self.message,
            "details": self.details,
        }


class ConfigError(AesError):
    pass


class PathSafetyError(AesError):
    pass


class StorageError(AesError):
    pass


class StorageVersionError(StorageError):
    def __init__(
        self,
        message: str,
        *,
        actual: int,
        current: int,
        min_supported: int,
        details: dict[str, Any] | None = None,
    ) -> None:
        self.actual = actual
        self.current = current
        self.min_supported = min_supported
        super().__init__(
            ErrorCode.STORAGE_VERSION,
            message,
            details={
                **(details or {}),
                "actual": actual,
                "current": current,
                "min_supported": min_supported,
            },
        )


class StorageNotInitializedError(StorageError):
    def __init__(self, message: str = "storage is not initialized; run migrations first") -> None:
        super().__init__(ErrorCode.STORAGE_UNINITIALIZED, message)


class MigrationError(StorageError):
    pass


class BackupError(StorageError):
    pass


class PluginError(AesError):
    pass


class ProviderError(AesError):
    pass


class ProviderUnavailableError(ProviderError):
    pass


class EventBusError(AesError):
    pass


class FileTransactionError(AesError):
    pass


class SourceError(AesError):
    pass


class SourceUrlError(SourceError):
    pass


class SourceUnsupportedError(SourceError):
    pass


class GitError(SourceError):
    pass


class SnapshotError(SourceError):
    pass


class SyncError(SourceError):
    pass


class MirrorError(SourceError):
    pass


class LicenseError(SourceError):
    pass


class DiffError(SourceError):
    pass


class ReviewRequiredError(AesError):
    def __init__(
        self,
        message: str,
        *,
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(
            ErrorCode.REVIEW_REQUIRED,
            message,
            category=ErrorCategory.REVIEW,
            details=details,
        )


class OperationNotAllowedError(AesError):
    pass
