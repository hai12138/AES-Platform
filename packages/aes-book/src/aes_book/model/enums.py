"""Machine-stable enums for the source mirror domain."""

from __future__ import annotations

from enum import Enum


class SourceKind(str, Enum):
    GIT = "git"
    LOCAL_GIT = "local_git"
    LOCAL_DIR = "local_dir"
    WEB = "web"
    DOCUMENT = "document"


class SourceStatus(str, Enum):
    DISCOVERED = "DISCOVERED"
    CONFIGURED = "CONFIGURED"
    SYNCING = "SYNCING"
    READY = "READY"
    FAILED = "FAILED"
    REVIEW_REQUIRED = "REVIEW_REQUIRED"
    SUPERSEDED = "SUPERSEDED"
    ARCHIVED = "ARCHIVED"


class SnapshotStatus(str, Enum):
    READY = "READY"
    SUPERSEDED = "SUPERSEDED"
    ARCHIVED = "ARCHIVED"


class SyncRunStatus(str, Enum):
    RUNNING = "RUNNING"
    SUCCEEDED = "SUCCEEDED"
    FAILED = "FAILED"


class ChangeKind(str, Enum):
    ADDED = "ADDED"
    MODIFIED = "MODIFIED"
    DELETED = "DELETED"
    RENAMED = "RENAMED"


class FileType(str, Enum):
    MARKDOWN = "markdown"
    CODE = "code"
    DATA = "data"
    DOCUMENT = "document"
    IMAGE = "image"
    OTHER = "other"


class LicenseDetectionMethod(str, Enum):
    DECLARED = "declared"
    FILE_SCAN = "file_scan"
    SPDX_MATCH = "spdx_match"
    UNRECOGNIZED_FILE = "unrecognized_file"
    NONE_FOUND = "none_found"


class LicenseReviewStatus(str, Enum):
    NOT_REQUIRED = "NOT_REQUIRED"
    PENDING = "PENDING"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"


class ExternalReferenceStatus(str, Enum):
    REGISTERED = "REGISTERED"
    REVIEW_REQUIRED = "REVIEW_REQUIRED"
    CLONED = "CLONED"
    ARCHIVED = "ARCHIVED"


class ExternalReferenceType(str, Enum):
    EXPERIMENT = "experiment"
    EXAMPLE = "example"
    DEPENDENCY = "dependency"
    UNKNOWN = "unknown"
