"""SQLAlchemy models for the S2 source governance tables.

The central Alembic chain (aes-storage/migrations) creates these tables in
revision 0002; this module mirrors the schema for ORM access.
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from aes_storage.models.base import Base


def _utcnow() -> datetime:
    return datetime.now().astimezone().replace(tzinfo=None)


class SourceDefinitionModel(Base):
    __tablename__ = "source_definitions"

    id: Mapped[str] = mapped_column(String(128), primary_key=True)
    kind: Mapped[str] = mapped_column(String(32), nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    repository_url: Mapped[str] = mapped_column(Text, nullable=False)
    default_branch: Mapped[str] = mapped_column(String(255), nullable=False)
    pinned_branch: Mapped[str | None] = mapped_column(String(255))
    pinned_commit: Mapped[str | None] = mapped_column(String(40))
    canonical_language: Mapped[str] = mapped_column(String(32), nullable=False)
    canonical_path: Mapped[str] = mapped_column(String(255), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    config: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    last_error: Mapped[str | None] = mapped_column(Text)
    discovered_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    configured_at: Mapped[datetime | None] = mapped_column(DateTime)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)


class SourceSnapshotModel(Base):
    __tablename__ = "source_snapshots"
    __table_args__ = (UniqueConstraint("source_id", "commit_sha", name="uq_snapshots_source_commit"),)

    id: Mapped[str] = mapped_column(String(255), primary_key=True)
    source_id: Mapped[str] = mapped_column(
        String(128),
        ForeignKey("source_definitions.id", ondelete="CASCADE"),
        nullable=False,
    )
    commit_sha: Mapped[str] = mapped_column(String(40), nullable=False)
    branch: Mapped[str] = mapped_column(String(255), nullable=False)
    repository_url: Mapped[str] = mapped_column(Text, nullable=False)
    sync_time: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    canonical_language: Mapped[str] = mapped_column(String(32), nullable=False)
    canonical_path: Mapped[str] = mapped_column(String(255), nullable=False)
    license_id: Mapped[str | None] = mapped_column(String(128))
    license_review_required: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    file_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    chapter_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    experiment_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    external_repository_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    manifest_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="READY")
    status_file_path: Mapped[str | None] = mapped_column(String(512))
    status_file_hash: Mapped[str | None] = mapped_column(String(64))
    parser_version: Mapped[str] = mapped_column(String(32), nullable=False)
    meta: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    activated_at: Mapped[datetime | None] = mapped_column(DateTime)


class SourceFileModel(Base):
    __tablename__ = "source_files"
    __table_args__ = (UniqueConstraint("snapshot_id", "rel_path", name="uq_source_files_snapshot_path"),)

    id: Mapped[str] = mapped_column(String(255), primary_key=True)
    snapshot_id: Mapped[str] = mapped_column(
        String(255),
        ForeignKey("source_snapshots.id", ondelete="CASCADE"),
        nullable=False,
    )
    rel_path: Mapped[str] = mapped_column(Text, nullable=False)
    file_type: Mapped[str] = mapped_column(String(32), nullable=False)
    size: Mapped[int] = mapped_column(Integer, nullable=False)
    sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    is_canonical: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    is_translation: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)


class SourceSyncRunModel(Base):
    __tablename__ = "source_sync_runs"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    source_id: Mapped[str] = mapped_column(
        String(128),
        ForeignKey("source_definitions.id", ondelete="CASCADE"),
        nullable=False,
    )
    operation: Mapped[str] = mapped_column(String(32), nullable=False, default="sync")
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    started_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime)
    from_commit: Mapped[str | None] = mapped_column(String(40))
    to_commit: Mapped[str | None] = mapped_column(String(40))
    result_snapshot_id: Mapped[str | None] = mapped_column(
        String(255),
        ForeignKey("source_snapshots.id", ondelete="SET NULL"),
    )
    error: Mapped[str | None] = mapped_column(Text)
    meta: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)


class SourceDiffModel(Base):
    __tablename__ = "source_diffs"
    __table_args__ = (UniqueConstraint("to_snapshot_id", name="uq_source_diffs_to_snapshot"),)

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    source_id: Mapped[str] = mapped_column(
        String(128),
        ForeignKey("source_definitions.id", ondelete="CASCADE"),
        nullable=False,
    )
    from_snapshot_id: Mapped[str | None] = mapped_column(
        String(255),
        ForeignKey("source_snapshots.id", ondelete="SET NULL"),
    )
    to_snapshot_id: Mapped[str] = mapped_column(
        String(255),
        ForeignKey("source_snapshots.id", ondelete="CASCADE"),
        nullable=False,
    )
    from_commit: Mapped[str | None] = mapped_column(String(40))
    to_commit: Mapped[str] = mapped_column(String(40), nullable=False)
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    license_changed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    status_file_changed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    external_references_changed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)


class SourceDiffChangeModel(Base):
    __tablename__ = "source_diff_changes"
    __table_args__ = (UniqueConstraint("diff_id", "rel_path", name="uq_source_diff_changes_diff_path"),)

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    diff_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("source_diffs.id", ondelete="CASCADE"),
        nullable=False,
    )
    change_kind: Mapped[str] = mapped_column(String(16), nullable=False)
    rel_path: Mapped[str] = mapped_column(Text, nullable=False)
    from_rel_path: Mapped[str | None] = mapped_column(Text)
    from_sha: Mapped[str | None] = mapped_column(String(64))
    to_sha: Mapped[str | None] = mapped_column(String(64))
    content_hash_changed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)


class LicenseManifestModel(Base):
    __tablename__ = "license_manifests"
    __table_args__ = (
        UniqueConstraint("source_id", "commit_sha", name="uq_license_source_commit"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    source_id: Mapped[str | None] = mapped_column(
        String(128),
        ForeignKey("source_definitions.id", ondelete="CASCADE"),
    )
    external_reference_id: Mapped[str | None] = mapped_column(
        String(64),
        ForeignKey("external_references.id", ondelete="CASCADE"),
    )
    repository_url: Mapped[str] = mapped_column(Text, nullable=False)
    commit_sha: Mapped[str | None] = mapped_column(String(40))
    license_id: Mapped[str | None] = mapped_column(String(128))
    license_file_path: Mapped[str | None] = mapped_column(Text)
    detection_method: Mapped[str] = mapped_column(String(32), nullable=False)
    confidence: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    allow_local_clone: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    allow_redistribution: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    allow_packaging: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    requires_review: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    review_status: Mapped[str] = mapped_column(String(32), nullable=False, default="PENDING")
    detected_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)


class ExternalReferenceModel(Base):
    __tablename__ = "external_references"
    __table_args__ = (
        UniqueConstraint("snapshot_id", "repository_url", name="uq_external_snapshot_url"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    source_id: Mapped[str] = mapped_column(
        String(128),
        ForeignKey("source_definitions.id", ondelete="CASCADE"),
        nullable=False,
    )
    snapshot_id: Mapped[str] = mapped_column(
        String(255),
        ForeignKey("source_snapshots.id", ondelete="CASCADE"),
        nullable=False,
    )
    repository_url: Mapped[str] = mapped_column(Text, nullable=False)
    referenced_by: Mapped[str] = mapped_column(Text, nullable=False)
    reference_type: Mapped[str] = mapped_column(String(32), nullable=False, default="unknown")
    commit_sha: Mapped[str | None] = mapped_column(String(40))
    branch: Mapped[str | None] = mapped_column(String(255))
    license_id: Mapped[str | None] = mapped_column(String(128))
    license_review_required: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="REGISTERED")
    discovered_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)


class ActiveSnapshotPointerModel(Base):
    __tablename__ = "active_snapshot_pointer"

    source_id: Mapped[str] = mapped_column(
        String(128),
        ForeignKey("source_definitions.id", ondelete="CASCADE"),
        primary_key=True,
    )
    snapshot_id: Mapped[str] = mapped_column(
        String(255),
        ForeignKey("source_snapshots.id", ondelete="RESTRICT"),
        nullable=False,
    )
    activated_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    previous_snapshot_id: Mapped[str | None] = mapped_column(String(255))
    activated_by: Mapped[str] = mapped_column(String(32), nullable=False, default="sync")
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)


__all__ = [
    "SourceDefinitionModel",
    "SourceSnapshotModel",
    "SourceFileModel",
    "SourceSyncRunModel",
    "SourceDiffModel",
    "SourceDiffChangeModel",
    "LicenseManifestModel",
    "ExternalReferenceModel",
    "ActiveSnapshotPointerModel",
]
