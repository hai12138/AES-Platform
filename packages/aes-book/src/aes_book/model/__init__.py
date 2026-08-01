"""Source mirror domain model (S2)."""

from aes_book.model.enums import (
    ChangeKind,
    ExternalReferenceStatus,
    ExternalReferenceType,
    FileType,
    LicenseDetectionMethod,
    LicenseReviewStatus,
    SnapshotStatus,
    SourceKind,
    SourceStatus,
    SyncRunStatus,
)
from aes_book.model.types import (
    DiffChange,
    DiffSummary,
    ExternalReference,
    FileManifestEntry,
    LicenseManifest,
    SnapshotMetadata,
    SourceDefinition,
    SourceStatusInfo,
    StatusFileEntry,
    SyncResult,
)

__all__ = [
    "SourceKind",
    "SourceStatus",
    "SnapshotStatus",
    "SyncRunStatus",
    "ChangeKind",
    "FileType",
    "LicenseDetectionMethod",
    "LicenseReviewStatus",
    "ExternalReferenceStatus",
    "ExternalReferenceType",
    "SourceDefinition",
    "SourceStatusInfo",
    "FileManifestEntry",
    "StatusFileEntry",
    "SnapshotMetadata",
    "LicenseManifest",
    "ExternalReference",
    "DiffChange",
    "DiffSummary",
    "SyncResult",
]
