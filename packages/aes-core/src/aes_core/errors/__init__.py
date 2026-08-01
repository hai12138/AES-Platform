"""Unified error model for AES Lab."""

from aes_core.errors.base import (
    AesError,
    BackupError,
    ConfigError,
    EventBusError,
    FileTransactionError,
    MigrationError,
    OperationNotAllowedError,
    PathSafetyError,
    PluginError,
    ProviderError,
    ProviderUnavailableError,
    ReviewRequiredError,
    StorageError,
    StorageNotInitializedError,
    StorageVersionError,
)
from aes_core.errors.codes import ErrorCategory, ErrorCode

__all__ = [
    "AesError",
    "ErrorCategory",
    "ErrorCode",
    "ConfigError",
    "PathSafetyError",
    "StorageError",
    "StorageVersionError",
    "StorageNotInitializedError",
    "MigrationError",
    "BackupError",
    "PluginError",
    "ProviderError",
    "ProviderUnavailableError",
    "EventBusError",
    "FileTransactionError",
    "ReviewRequiredError",
    "OperationNotAllowedError",
]
