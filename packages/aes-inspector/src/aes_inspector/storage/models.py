"""SQLAlchemy models for S8 inspector tables (created by 0008)."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from aes_storage.models.base import Base


class ProjectModel(Base):
    __tablename__ = "projects"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    project_id: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    root_ref: Mapped[str] = mapped_column(Text, nullable=False, default="")
    # Full absolute path of the imported project (E2). Legacy rows may be empty.
    root_path: Mapped[str] = mapped_column(Text, nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)


class ProjectInstanceModel(Base):
    __tablename__ = "project_instances"
    __table_args__ = (
        UniqueConstraint("project_id", "instance_id", name="uq_project_instance"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    project_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("projects.project_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    instance_id: Mapped[str] = mapped_column(String(64), nullable=False)
    root_path_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)


class ProjectScanModel(Base):
    __tablename__ = "project_scans"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    scan_id: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    project_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("projects.project_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    scan_version: Mapped[str] = mapped_column(String(16), nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="COMPLETED")
    partial: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    interrupt_reason: Mapped[str] = mapped_column(Text, nullable=False, default="")
    file_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    total_bytes: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    content_fingerprint: Mapped[str] = mapped_column(String(64), nullable=False)
    detector_versions: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    skipped: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    scanned_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)


class ProjectFileModel(Base):
    __tablename__ = "project_files"
    __table_args__ = (
        UniqueConstraint("scan_id", "rel_path", name="uq_project_file"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    scan_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("project_scans.scan_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    rel_path: Mapped[str] = mapped_column(Text, nullable=False)
    size: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    is_binary: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    invalid_utf8: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    language_hint: Mapped[str] = mapped_column(String(32), nullable=False, default="")
    depth: Mapped[int] = mapped_column(Integer, nullable=False, default=0)


class ProjectFileFingerprintModel(Base):
    __tablename__ = "project_file_fingerprints"
    __table_args__ = (
        UniqueConstraint("scan_id", "rel_path", name="uq_project_fingerprint"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    scan_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("project_scans.scan_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    rel_path: Mapped[str] = mapped_column(Text, nullable=False)
    fingerprint: Mapped[str] = mapped_column(String(64), nullable=False)
    permissions_risk: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    is_sensitive: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    sensitive_kind: Mapped[str] = mapped_column(String(32), nullable=False, default="")


class DetectorRegistryModel(Base):
    __tablename__ = "detector_registry"
    __table_args__ = (
        UniqueConstraint("detector_id", "version", name="uq_detector_version"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    detector_id: Mapped[str] = mapped_column(String(64), nullable=False)
    version: Mapped[str] = mapped_column(String(32), nullable=False)
    capability: Mapped[str] = mapped_column(String(128), nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)


class DetectionModel(Base):
    __tablename__ = "detections"
    __table_args__ = (
        UniqueConstraint("scan_id", "detection_id", name="uq_scan_detection"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    scan_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("project_scans.scan_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    detection_id: Mapped[str] = mapped_column(String(64), nullable=False)
    detector_id: Mapped[str] = mapped_column(String(64), nullable=False)
    detector_version: Mapped[str] = mapped_column(String(32), nullable=False)
    capability: Mapped[str] = mapped_column(String(128), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    confidence: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    evidence: Mapped[str] = mapped_column(Text, nullable=False, default="")
    files: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    locations: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    reason: Mapped[str] = mapped_column(Text, nullable=False, default="")
    alternatives: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    diagnostics: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)


class ProjectInventoryModel(Base):
    __tablename__ = "project_inventories"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    scan_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("project_scans.scan_id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
    )
    project_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("projects.project_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    payload: Mapped[str] = mapped_column(Text, nullable=False)
    content_fingerprint: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)


class ProjectCapabilityModel(Base):
    __tablename__ = "project_capabilities"
    __table_args__ = (
        UniqueConstraint("project_id", "node_id", name="uq_project_capability"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    project_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("projects.project_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    node_id: Mapped[str] = mapped_column(String(128), nullable=False)
    node_type: Mapped[str] = mapped_column(String(32), nullable=False)
    label: Mapped[str] = mapped_column(String(255), nullable=False)
    evidence: Mapped[str] = mapped_column(Text, nullable=False, default="")
    confidence: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    files: Mapped[str] = mapped_column(Text, nullable=False, default="[]")


class ProjectCapabilityEdgeModel(Base):
    __tablename__ = "project_capability_edges"
    __table_args__ = (
        UniqueConstraint("project_id", "edge_id", name="uq_project_capability_edge"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    project_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("projects.project_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    edge_id: Mapped[str] = mapped_column(String(128), nullable=False)
    edge_type: Mapped[str] = mapped_column(String(32), nullable=False)
    from_node_id: Mapped[str] = mapped_column(String(128), nullable=False)
    to_node_id: Mapped[str] = mapped_column(String(128), nullable=False)
    evidence: Mapped[str] = mapped_column(Text, nullable=False, default="")
    confidence: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    files: Mapped[str] = mapped_column(Text, nullable=False, default="[]")


class ProfileRecommendationModel(Base):
    __tablename__ = "profile_recommendations"
    __table_args__ = (
        UniqueConstraint("scan_id", "profile_id", name="uq_profile_recommendation"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    scan_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("project_scans.scan_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    profile_id: Mapped[str] = mapped_column(String(128), nullable=False)
    profile_version: Mapped[str] = mapped_column(String(32), nullable=False, default="")
    recommendation: Mapped[str] = mapped_column(String(32), nullable=False)
    confidence: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    evidence: Mapped[str] = mapped_column(Text, nullable=False, default="")
    reason: Mapped[str] = mapped_column(Text, nullable=False, default="")
    missing_evidence: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    conflicting_evidence: Mapped[str] = mapped_column(Text, nullable=False, default="[]")


class ProjectProfileSelectionModel(Base):
    __tablename__ = "project_profile_selections"
    __table_args__ = (
        UniqueConstraint("project_id", "profile_id", name="uq_project_profile_selection"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    project_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("projects.project_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    profile_id: Mapped[str] = mapped_column(String(128), nullable=False)
    source: Mapped[str] = mapped_column(String(32), nullable=False, default="recommended")
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
