"""Machine-stable error codes and categories."""

from __future__ import annotations

from enum import Enum


class ErrorCategory(str, Enum):
    CONFIG = "config"
    PATH = "path"
    STORAGE = "storage"
    MIGRATION = "migration"
    BACKUP = "backup"
    PLUGIN = "plugin"
    PROVIDER = "provider"
    EVENT = "event"
    FILE = "file"
    VERSION = "version"
    OPERATION = "operation"
    REVIEW = "review"
    INTERNAL = "internal"


class ErrorCode(str, Enum):
    CFG_PARSE = "cfg.parse"
    CFG_INVALID = "cfg.invalid"
    CFG_WRITE_DENIED = "cfg.write_denied"
    PATH_TRAVERSAL = "path.traversal"
    PATH_OUTSIDE_ROOT = "path.outside_root"
    PATH_SYMLINK_ESCAPE = "path.symlink_escape"
    PATH_NOT_FOUND = "path.not_found"
    STORAGE_OPEN = "storage.open"
    STORAGE_UNINITIALIZED = "storage.uninitialized"
    STORAGE_VERSION = "storage.version"
    STORAGE_OPERATION = "storage.operation"
    MIGRATION_FAILED = "migration.failed"
    BACKUP_FAILED = "backup.failed"
    BACKUP_VERIFY_FAILED = "backup.verify_failed"
    RESTORE_FAILED = "backup.restore_failed"
    PLUGIN_NOT_FOUND = "plugin.not_found"
    PLUGIN_INVALID = "plugin.invalid"
    PLUGIN_CONFLICT = "plugin.conflict"
    PLUGIN_ACTIVATION_FAILED = "plugin.activation_failed"
    PROVIDER_NOT_FOUND = "provider.not_found"
    PROVIDER_UNAVAILABLE = "provider.unavailable"
    PROVIDER_INIT_FAILED = "provider.init_failed"
    EVENT_HANDLER_FAILED = "event.handler_failed"
    EVENT_BUS_CLOSED = "event.bus_closed"
    FILE_WRITE_FAILED = "file.write_failed"
    FILE_ROLLBACK_FAILED = "file.rollback_failed"
    OP_NOT_ALLOWED = "operation.not_allowed"
    REVIEW_REQUIRED = "review.required"
    INTERNAL = "internal.error"


_CATEGORY_BY_CODE: dict[ErrorCode, ErrorCategory] = {
    ErrorCode.CFG_PARSE: ErrorCategory.CONFIG,
    ErrorCode.CFG_INVALID: ErrorCategory.CONFIG,
    ErrorCode.CFG_WRITE_DENIED: ErrorCategory.CONFIG,
    ErrorCode.PATH_TRAVERSAL: ErrorCategory.PATH,
    ErrorCode.PATH_OUTSIDE_ROOT: ErrorCategory.PATH,
    ErrorCode.PATH_SYMLINK_ESCAPE: ErrorCategory.PATH,
    ErrorCode.PATH_NOT_FOUND: ErrorCategory.PATH,
    ErrorCode.STORAGE_OPEN: ErrorCategory.STORAGE,
    ErrorCode.STORAGE_UNINITIALIZED: ErrorCategory.STORAGE,
    ErrorCode.STORAGE_VERSION: ErrorCategory.VERSION,
    ErrorCode.STORAGE_OPERATION: ErrorCategory.STORAGE,
    ErrorCode.MIGRATION_FAILED: ErrorCategory.MIGRATION,
    ErrorCode.BACKUP_FAILED: ErrorCategory.BACKUP,
    ErrorCode.BACKUP_VERIFY_FAILED: ErrorCategory.BACKUP,
    ErrorCode.RESTORE_FAILED: ErrorCategory.BACKUP,
    ErrorCode.PLUGIN_NOT_FOUND: ErrorCategory.PLUGIN,
    ErrorCode.PLUGIN_INVALID: ErrorCategory.PLUGIN,
    ErrorCode.PLUGIN_CONFLICT: ErrorCategory.PLUGIN,
    ErrorCode.PLUGIN_ACTIVATION_FAILED: ErrorCategory.PLUGIN,
    ErrorCode.PROVIDER_NOT_FOUND: ErrorCategory.PROVIDER,
    ErrorCode.PROVIDER_UNAVAILABLE: ErrorCategory.PROVIDER,
    ErrorCode.PROVIDER_INIT_FAILED: ErrorCategory.PROVIDER,
    ErrorCode.EVENT_HANDLER_FAILED: ErrorCategory.EVENT,
    ErrorCode.EVENT_BUS_CLOSED: ErrorCategory.EVENT,
    ErrorCode.FILE_WRITE_FAILED: ErrorCategory.FILE,
    ErrorCode.FILE_ROLLBACK_FAILED: ErrorCategory.FILE,
    ErrorCode.OP_NOT_ALLOWED: ErrorCategory.OPERATION,
    ErrorCode.REVIEW_REQUIRED: ErrorCategory.REVIEW,
    ErrorCode.INTERNAL: ErrorCategory.INTERNAL,
}


def category_for(code: ErrorCode) -> ErrorCategory:
    return _CATEGORY_BY_CODE.get(code, ErrorCategory.INTERNAL)
