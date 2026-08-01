"""Typed domain objects for source mirroring (S2)."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime
from typing import Any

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


def _iso(value: datetime | None) -> str | None:
    return value.isoformat() if value is not None else None


def _dt(value: str | datetime | None) -> datetime | None:
    if value is None or isinstance(value, datetime):
        return value
    return datetime.fromisoformat(value)


@dataclass(frozen=True)
class SourceDefinition:
    """A registered content source (first-class Source Definition)."""

    source_id: str
    kind: SourceKind
    name: str
    repository_url: str
    default_branch: str
    pinned_branch: str | None = None
    pinned_commit: str | None = None
    canonical_language: str = "zh-CN"
    canonical_path: str = "book/"
    config: dict[str, Any] = field(default_factory=dict)
    status: SourceStatus = SourceStatus.DISCOVERED
    last_error: dict[str, Any] | None = None

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["kind"] = self.kind.value
        data["status"] = self.status.value
        return data

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "SourceDefinition":
        return cls(
            source_id=str(data["source_id"]),
            kind=SourceKind(data["kind"]),
            name=str(data["name"]),
            repository_url=str(data["repository_url"]),
            default_branch=str(data["default_branch"]),
            pinned_branch=data.get("pinned_branch"),
            pinned_commit=data.get("pinned_commit"),
            canonical_language=str(data.get("canonical_language", "zh-CN")),
            canonical_path=str(data.get("canonical_path", "book/")),
            config=dict(data.get("config") or {}),
            status=SourceStatus(data.get("status", "DISCOVERED")),
            last_error=data.get("last_error"),
        )


@dataclass(frozen=True)
class SourceStatusInfo:
    status: SourceStatus
    remote_commit: str | None = None
    mirror_commit: str | None = None
    message: str = ""


@dataclass(frozen=True)
class FileManifestEntry:
    rel_path: str
    size: int
    sha256: str
    file_type: FileType
    is_canonical: bool
    is_translation: bool

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["file_type"] = self.file_type.value
        return data

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "FileManifestEntry":
        return cls(
            rel_path=str(data["rel_path"]),
            size=int(data["size"]),
            sha256=str(data["sha256"]),
            file_type=FileType(data["file_type"]),
            is_canonical=bool(data["is_canonical"]),
            is_translation=bool(data["is_translation"]),
        )


@dataclass(frozen=True)
class StatusFileEntry:
    """A raw registration row parsed from the source status file.

    S2 registers rows and their distinct status dimensions without claiming any
    experiment result; authoritative experiment status import is delivered in S5.
    """

    line_no: int
    raw: str
    cells: list[str] = field(default_factory=list)
    experiment_id: str | None = None
    directory_exists: bool | None = None
    deps_installable: bool | None = None
    runnable: bool | None = None
    passed: bool | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class SnapshotMetadata:
    snapshot_id: str
    source_id: str
    repository_url: str
    branch: str
    commit_sha: str
    sync_time: datetime
    canonical_language: str
    canonical_path: str
    license_id: str | None
    license_review_required: bool
    file_count: int
    chapter_count: int
    experiment_count: int
    external_repository_count: int
    content_hash: str
    manifest_hash: str
    status: SnapshotStatus
    status_file_path: str | None
    status_file_hash: str | None
    parser_version: str
    meta: dict[str, Any]
    created_at: datetime
    activated_at: datetime | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "snapshot_id": self.snapshot_id,
            "source_id": self.source_id,
            "repository": self.repository_url,
            "repository_url": self.repository_url,
            "branch": self.branch,
            "commit_sha": self.commit_sha,
            "sync_time": _iso(self.sync_time),
            "canonical_language": self.canonical_language,
            "canonical_path": self.canonical_path,
            "license": self.license_id,
            "file_count": self.file_count,
            "chapter_count": self.chapter_count,
            "experiment_count": self.experiment_count,
            "external_repository_count": self.external_repository_count,
            "content_hash": self.content_hash,
            "manifest_hash": self.manifest_hash,
            "status": self.status.value,
            "status_file_path": self.status_file_path,
            "status_file_hash": self.status_file_hash,
            "parser_version": self.parser_version,
            "meta": self.meta,
            "created_at": _iso(self.created_at),
            "activated_at": _iso(self.activated_at),
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "SnapshotMetadata":
        return cls(
            snapshot_id=str(data["snapshot_id"]),
            source_id=str(data["source_id"]),
            repository_url=str(data["repository_url"]),
            branch=str(data["branch"]),
            commit_sha=str(data["commit_sha"]),
            sync_time=datetime.fromisoformat(data["sync_time"]),
            canonical_language=str(data["canonical_language"]),
            canonical_path=str(data["canonical_path"]),
            license_id=data.get("license"),
            license_review_required=bool(data.get("license_review_required", False)),
            file_count=int(data.get("file_count", 0)),
            chapter_count=int(data.get("chapter_count", 0)),
            experiment_count=int(data.get("experiment_count", 0)),
            external_repository_count=int(data.get("external_repository_count", 0)),
            content_hash=str(data["content_hash"]),
            manifest_hash=str(data["manifest_hash"]),
            status=SnapshotStatus(data.get("status", "READY")),
            status_file_path=data.get("status_file_path"),
            status_file_hash=data.get("status_file_hash"),
            parser_version=str(data["parser_version"]),
            meta=dict(data.get("meta") or {}),
            created_at=datetime.fromisoformat(data["created_at"]),
            activated_at=_dt(data.get("activated_at")),
        )


@dataclass(frozen=True)
class LicenseManifest:
    license_id: str | None
    license_file_path: str | None
    detection_method: LicenseDetectionMethod
    confidence: float
    allow_local_clone: bool
    allow_redistribution: bool
    allow_packaging: bool
    requires_review: bool
    review_status: LicenseReviewStatus
    detected_at: datetime | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "license_id": self.license_id,
            "license_file_path": self.license_file_path,
            "detection_method": self.detection_method.value,
            "confidence": self.confidence,
            "allow_local_clone": self.allow_local_clone,
            "allow_redistribution": self.allow_redistribution,
            "allow_packaging": self.allow_packaging,
            "requires_review": self.requires_review,
            "review_status": self.review_status.value,
            "detected_at": _iso(self.detected_at),
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "LicenseManifest":
        return cls(
            license_id=data.get("license_id"),
            license_file_path=data.get("license_file_path"),
            detection_method=LicenseDetectionMethod(data["detection_method"]),
            confidence=float(data.get("confidence", 0.0)),
            allow_local_clone=bool(data.get("allow_local_clone", False)),
            allow_redistribution=bool(data.get("allow_redistribution", False)),
            allow_packaging=bool(data.get("allow_packaging", False)),
            requires_review=bool(data.get("requires_review", True)),
            review_status=LicenseReviewStatus(data.get("review_status", "PENDING")),
            detected_at=_dt(data.get("detected_at")),
        )


@dataclass(frozen=True)
class ExternalReference:
    repository_url: str
    referenced_by: str
    reference_type: ExternalReferenceType
    commit_sha: str | None
    branch: str | None
    license_id: str | None
    status: ExternalReferenceStatus
    license_review_required: bool

    def to_dict(self) -> dict[str, Any]:
        return {
            "repository_url": self.repository_url,
            "referenced_by": self.referenced_by,
            "reference_type": self.reference_type.value,
            "commit_sha": self.commit_sha,
            "branch": self.branch,
            "license_id": self.license_id,
            "status": self.status.value,
            "license_review_required": self.license_review_required,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "ExternalReference":
        return cls(
            repository_url=str(data["repository_url"]),
            referenced_by=str(data["referenced_by"]),
            reference_type=ExternalReferenceType(data.get("reference_type", "unknown")),
            commit_sha=data.get("commit_sha"),
            branch=data.get("branch"),
            license_id=data.get("license_id"),
            status=ExternalReferenceStatus(data.get("status", "REGISTERED")),
            license_review_required=bool(data.get("license_review_required", True)),
        )


@dataclass(frozen=True)
class DiffChange:
    change_kind: ChangeKind
    rel_path: str
    from_rel_path: str | None = None
    from_sha: str | None = None
    to_sha: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self) | {"change_kind": self.change_kind.value}

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "DiffChange":
        return cls(
            change_kind=ChangeKind(data["change_kind"]),
            rel_path=str(data["rel_path"]),
            from_rel_path=data.get("from_rel_path"),
            from_sha=data.get("from_sha"),
            to_sha=data.get("to_sha"),
        )


@dataclass(frozen=True)
class DiffSummary:
    added: int
    modified: int
    deleted: int
    renamed: int
    license_changed: bool
    status_file_changed: bool
    external_references_changed: bool

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "DiffSummary":
        return cls(
            added=int(data["added"]),
            modified=int(data["modified"]),
            deleted=int(data["deleted"]),
            renamed=int(data["renamed"]),
            license_changed=bool(data["license_changed"]),
            status_file_changed=bool(data["status_file_changed"]),
            external_references_changed=bool(data["external_references_changed"]),
        )


@dataclass(frozen=True)
class SyncResult:
    source_id: str
    sync_run_id: str
    status: SyncRunStatus
    snapshot: SnapshotMetadata | None
    duplicate: bool
    activated: bool
    error: dict[str, Any] | None = None
