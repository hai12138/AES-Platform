"""SQLAlchemy models for S8 validator tables (created by 0008)."""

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

# Ensure the projects table is registered in the shared metadata so FKs
# declared by validator models resolve (aes-validator depends on aes-inspector).
from aes_inspector.storage import models as _inspector_models  # noqa: F401


class AuditModel(Base):
    __tablename__ = "audits"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    audit_id: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    project_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("projects.project_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    standard_release: Mapped[str] = mapped_column(String(32), nullable=False)
    standard_snapshot: Mapped[str] = mapped_column(String(64), nullable=False)
    standard_fingerprint: Mapped[str] = mapped_column(String(64), nullable=False)
    profile_ids: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    profile_versions: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    started_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="COMPLETED")


class AuditRuleApplicabilityModel(Base):
    __tablename__ = "audit_rule_applicability"
    __table_args__ = (
        UniqueConstraint("audit_id", "rule_id", name="uq_audit_applicability"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    audit_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("audits.audit_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    rule_id: Mapped[str] = mapped_column(String(64), nullable=False)
    rule_version: Mapped[str] = mapped_column(String(32), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False, default="")
    profile_ids: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    evidence: Mapped[str] = mapped_column(Text, nullable=False, default="")


class ValidatorRegistryModel(Base):
    __tablename__ = "validator_registry"
    __table_args__ = (
        UniqueConstraint("validator_id", "version", name="uq_validator_version"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    validator_id: Mapped[str] = mapped_column(String(64), nullable=False)
    version: Mapped[str] = mapped_column(String(32), nullable=False)
    manifest: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)


class ValidatorRunModel(Base):
    __tablename__ = "validator_runs"
    __table_args__ = (
        UniqueConstraint(
            "audit_id", "validator_id", "rule_id", name="uq_validator_run"
        ),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    audit_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("audits.audit_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    validator_id: Mapped[str] = mapped_column(String(64), nullable=False)
    validator_version: Mapped[str] = mapped_column(String(32), nullable=False)
    rule_id: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False)
    duration_ms: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    diagnostics: Mapped[str] = mapped_column(Text, nullable=False, default="[]")


class FindingModel(Base):
    __tablename__ = "findings"
    __table_args__ = (
        UniqueConstraint("finding_id", name="uq_finding_id"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    audit_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("audits.audit_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    finding_id: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    rule_id: Mapped[str] = mapped_column(String(64), nullable=False)
    rule_version: Mapped[str] = mapped_column(String(32), nullable=False)
    profile_ids: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    validator_id: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    validator_version: Mapped[str] = mapped_column(String(32), nullable=False, default="")
    status: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    severity: Mapped[str] = mapped_column(String(16), nullable=False)
    confidence: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    title: Mapped[str] = mapped_column(Text, nullable=False, default="")
    message: Mapped[str] = mapped_column(Text, nullable=False, default="")
    file: Mapped[str] = mapped_column(Text, nullable=False, default="")
    start_line: Mapped[int | None] = mapped_column(Integer)
    end_line: Mapped[int | None] = mapped_column(Integer)
    start_column: Mapped[int | None] = mapped_column(Integer)
    end_column: Mapped[int | None] = mapped_column(Integer)
    evidence_hash: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    risk: Mapped[str] = mapped_column(Text, nullable=False, default="")
    remediation: Mapped[str] = mapped_column(Text, nullable=False, default="")
    exception: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    related_findings: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    detected_at: Mapped[str] = mapped_column(String(64), nullable=False)
    # Idempotent approved-findings -> repair-task linkage (0019): a finding may
    # be associated with at most one repair task so "create fix task" never
    # spawns duplicates.
    task_id: Mapped[str | None] = mapped_column(String(64), index=True)
    fix_task_status: Mapped[str] = mapped_column(String(16), nullable=False, default="")


class FindingEvidenceModel(Base):
    __tablename__ = "finding_evidence"
    __table_args__ = (
        UniqueConstraint("finding_id", "evidence_id", name="uq_finding_evidence"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    audit_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("audits.audit_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    finding_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("findings.finding_id", ondelete="CASCADE"),
        nullable=False,
    )
    evidence_id: Mapped[str] = mapped_column(String(64), nullable=False)
    evidence_type: Mapped[str] = mapped_column(String(32), nullable=False)
    file: Mapped[str] = mapped_column(Text, nullable=False, default="")
    location: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    excerpt: Mapped[str] = mapped_column(Text, nullable=False, default="")
    normalized_value: Mapped[str] = mapped_column(Text, nullable=False, default="")
    collector: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    collector_version: Mapped[str] = mapped_column(String(32), nullable=False, default="")
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    redaction: Mapped[str] = mapped_column(Text, nullable=False, default="")


class AuditScoreModel(Base):
    __tablename__ = "audit_scores"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    audit_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("audits.audit_id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
    )
    payload: Mapped[str] = mapped_column(Text, nullable=False)


class AuditReportModel(Base):
    __tablename__ = "audit_reports"
    __table_args__ = (
        UniqueConstraint("audit_id", "format", name="uq_audit_report_format"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    audit_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("audits.audit_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    format: Mapped[str] = mapped_column(String(16), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)


class AuditComparisonModel(Base):
    __tablename__ = "audit_comparisons"
    __table_args__ = (
        UniqueConstraint("old_audit_id", "new_audit_id", name="uq_audit_comparison"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    old_audit_id: Mapped[str] = mapped_column(String(64), nullable=False)
    new_audit_id: Mapped[str] = mapped_column(String(64), nullable=False)
    payload: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)


class FindingTaskAttemptModel(Base):
    """Full Finding -> Task attempt history (0020).

    A finding may be fixed several times (attempt 1 failed/voided -> attempt 2
    current). findings.task_id stays the CURRENT attempt; this table keeps the
    complete history so old evidence and old associations are never deleted.
    """

    __tablename__ = "finding_task_attempts"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    finding_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("findings.finding_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    audit_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    task_id: Mapped[str] = mapped_column(String(64), nullable=False)
    attempt_no: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="CREATED")
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)


class FindingReviewModel(Base):
    """Per-finding review decision (E2). Audits stay immutable; decisions are
    an idempotent layer on top (upsert on the audit_id+finding_id key)."""

    __tablename__ = "finding_reviews"
    __table_args__ = (
        UniqueConstraint("audit_id", "finding_id", name="uq_finding_review"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    audit_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("audits.audit_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    finding_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("findings.finding_id", ondelete="CASCADE"),
        nullable=False,
    )
    decision: Mapped[str] = mapped_column(String(16), nullable=False)
    note: Mapped[str] = mapped_column(Text, nullable=False, default="")
    reviewed_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)


class ProjectLockSnapshotModel(Base):
    __tablename__ = "project_lock_snapshots"
    __table_args__ = (
        UniqueConstraint("project_id", "lock_hash", name="uq_project_lock_snapshot"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    project_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("projects.project_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    lock_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    lock_content: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)


class ProjectDiagnosticModel(Base):
    __tablename__ = "project_diagnostics"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    project_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("projects.project_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    scan_id: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    level: Mapped[str] = mapped_column(String(16), nullable=False, default="WARN")
    code: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    message: Mapped[str] = mapped_column(Text, nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
