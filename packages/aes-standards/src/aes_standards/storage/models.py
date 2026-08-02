"""SQLAlchemy models for the S6 standards tables (created by 0006)."""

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


def _utcnow() -> datetime:
    return datetime.now().astimezone().replace(tzinfo=None)


class RuleCandidateModel(Base):
    __tablename__ = "rule_candidates"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    title: Mapped[str] = mapped_column(Text, nullable=False)
    summary: Mapped[str] = mapped_column(Text, nullable=False, default="")
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    proposed_level: Mapped[str] = mapped_column(String(16), nullable=False)
    proposed_status: Mapped[str] = mapped_column(String(32), nullable=False)
    category: Mapped[str] = mapped_column(String(128), nullable=False, default="")
    domain: Mapped[str] = mapped_column(String(16), nullable=False, index=True)
    rationale: Mapped[str] = mapped_column(Text, nullable=False)
    applies_to: Mapped[str] = mapped_column(Text, nullable=False, default="")
    requirements: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    prohibited_behaviors: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    risk_if_violated: Mapped[str] = mapped_column(Text, nullable=False, default="")
    remediation: Mapped[str] = mapped_column(Text, nullable=False, default="")
    verification_spec: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    source_knowledge: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    source_experiments: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    source_rules: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    evidence_level: Mapped[str] = mapped_column(String(4), nullable=False, index=True)
    evidence_assessment: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    generation_method: Mapped[str] = mapped_column(String(32), nullable=False)
    compiler_id: Mapped[str] = mapped_column(String(128), nullable=False)
    compiler_version: Mapped[str] = mapped_column(String(32), nullable=False)
    model_provider: Mapped[str | None] = mapped_column(String(128))
    model_name: Mapped[str | None] = mapped_column(String(128))
    prompt_version: Mapped[str | None] = mapped_column(String(32))
    confidence: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    review_status: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    review_reason: Mapped[str | None] = mapped_column(Text)
    parameters: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    dependencies: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    conflicts: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)


class RuleCandidateVersionModel(Base):
    __tablename__ = "rule_candidate_versions"
    __table_args__ = (
        UniqueConstraint("candidate_id", "version", name="uq_rule_candidate_version"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    candidate_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("rule_candidates.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    change_kind: Mapped[str] = mapped_column(String(32), nullable=False, default="ADDED")
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)


class RuleCandidateSourceModel(Base):
    __tablename__ = "rule_candidate_sources"
    __table_args__ = (
        UniqueConstraint("candidate_id", "source_kind", "source_id", name="uq_candidate_source"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    candidate_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("rule_candidates.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    source_kind: Mapped[str] = mapped_column(String(32), nullable=False)
    source_id: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(String(32), nullable=False, default="SUPPORTING")
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)


class EvidenceAssessmentModel(Base):
    __tablename__ = "evidence_assessments"
    __table_args__ = (
        UniqueConstraint("target_type", "target_id", name="uq_evidence_assessment_target"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    target_type: Mapped[str] = mapped_column(String(32), nullable=False)
    target_id: Mapped[str] = mapped_column(String(255), nullable=False)
    evidence_level: Mapped[str] = mapped_column(String(4), nullable=False)
    atom_sources: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    experiment_sources: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    project_validation_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    detail: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    review_status: Mapped[str] = mapped_column(String(32), nullable=False, default="GENERATED")
    calculated_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)


class StandardRuleModel(Base):
    __tablename__ = "standard_rules"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    rule_id: Mapped[str] = mapped_column(String(64), nullable=False, unique=True, index=True)
    current_version: Mapped[str] = mapped_column(String(32), nullable=False)
    title: Mapped[str] = mapped_column(Text, nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    level: Mapped[str] = mapped_column(String(16), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    category: Mapped[str] = mapped_column(String(128), nullable=False, default="")
    domain: Mapped[str] = mapped_column(String(16), nullable=False, index=True)
    scope: Mapped[str] = mapped_column(Text, nullable=False, default="")
    applies_to: Mapped[str] = mapped_column(Text, nullable=False, default="")
    requirement: Mapped[str] = mapped_column(Text, nullable=False, default="")
    rationale: Mapped[str] = mapped_column(Text, nullable=False, default="")
    risk: Mapped[str] = mapped_column(Text, nullable=False, default="")
    remediation: Mapped[str] = mapped_column(Text, nullable=False, default="")
    verification: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    evidence_level: Mapped[str] = mapped_column(String(4), nullable=False)
    provenance: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    parameters: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    dependencies: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    conflicts: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    exceptions: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    evidence_refs: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    candidate_refs: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    supersedes: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    superseded_by: Mapped[str | None] = mapped_column(String(64))
    introduced_in: Mapped[str | None] = mapped_column(String(32))
    deprecated_in: Mapped[str | None] = mapped_column(String(32))
    removed_in: Mapped[str | None] = mapped_column(String(32))
    maintainer: Mapped[str] = mapped_column(String(128), nullable=False, default="aes")
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime)
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)


class StandardRuleVersionModel(Base):
    __tablename__ = "standard_rule_versions"
    __table_args__ = (
        UniqueConstraint("rule_id", "version", name="uq_standard_rule_version"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    rule_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("standard_rules.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    version: Mapped[str] = mapped_column(String(32), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    change_kind: Mapped[str] = mapped_column(String(32), nullable=False, default="ADDED")
    published: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)


class RuleVerificationSpecModel(Base):
    __tablename__ = "rule_verification_specs"
    __table_args__ = (
        UniqueConstraint("rule_id", "version", name="uq_rule_verification_spec"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    rule_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("standard_rules.id", ondelete="CASCADE"),
        nullable=False,
    )
    version: Mapped[str] = mapped_column(String(32), nullable=False)
    verification_type: Mapped[str] = mapped_column(String(32), nullable=False)
    spec: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)


class RuleParameterModel(Base):
    __tablename__ = "rule_parameters"
    __table_args__ = (
        UniqueConstraint("rule_id", "version", "name", name="uq_rule_parameter"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    rule_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("standard_rules.id", ondelete="CASCADE"),
        nullable=False,
    )
    version: Mapped[str] = mapped_column(String(32), nullable=False)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    param_type: Mapped[str] = mapped_column(String(32), nullable=False, default="integer")
    default: Mapped[str] = mapped_column(Text, nullable=False, default="null")
    minimum: Mapped[float | None] = mapped_column(Float)
    maximum: Mapped[float | None] = mapped_column(Float)
    unit: Mapped[str | None] = mapped_column(String(64))
    source: Mapped[str] = mapped_column(String(32), nullable=False, default="rule")
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")


class RuleDependencyModel(Base):
    __tablename__ = "rule_dependencies"
    __table_args__ = (
        UniqueConstraint("rule_id", "depends_on", "relation", name="uq_rule_dependency"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    rule_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("standard_rules.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    depends_on: Mapped[str] = mapped_column(String(64), nullable=False)
    relation: Mapped[str] = mapped_column(String(32), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)


class RuleConflictModel(Base):
    __tablename__ = "rule_conflicts"
    __table_args__ = (
        UniqueConstraint("rule_id", "conflicts_with", "conflict_type", name="uq_rule_conflict"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    rule_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("standard_rules.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    conflicts_with: Mapped[str] = mapped_column(String(64), nullable=False)
    conflict_type: Mapped[str] = mapped_column(String(32), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    resolution_status: Mapped[str] = mapped_column(String(32), nullable=False, default="OPEN")
    resolution_note: Mapped[str] = mapped_column(Text, nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)


class RuleReviewModel(Base):
    __tablename__ = "rule_reviews"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    target_type: Mapped[str] = mapped_column(String(32), nullable=False)
    target_id: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    decision: Mapped[str] = mapped_column(String(32), nullable=False)
    reviewer_id: Mapped[str] = mapped_column(String(128), nullable=False)
    reviewer_type: Mapped[str] = mapped_column(String(32), nullable=False, default="HUMAN")
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    rule_id: Mapped[str | None] = mapped_column(String(128))
    evidence_level_before: Mapped[str | None] = mapped_column(String(4))
    evidence_level_after: Mapped[str | None] = mapped_column(String(4))
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)


class ProfileModel(Base):
    __tablename__ = "profiles"

    id: Mapped[str] = mapped_column(String(128), primary_key=True)
    profile_id: Mapped[str] = mapped_column(String(128), nullable=False, unique=True)
    current_version: Mapped[str] = mapped_column(String(32), nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    title: Mapped[str] = mapped_column(Text, nullable=False, default="")
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="DRAFT")
    base_profiles: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    enabled_rule_scopes: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    rules: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    excludes: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    rule_parameters: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    protected_rule_scope: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    required_capabilities: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    recommended_skills: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    required_evaluations: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    conflict_resolutions: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    templates: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    introduced_in: Mapped[str | None] = mapped_column(String(32))
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)


class ProfileVersionModel(Base):
    __tablename__ = "profile_versions"
    __table_args__ = (
        UniqueConstraint("profile_id", "version", name="uq_profile_version"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    profile_id: Mapped[str] = mapped_column(
        String(128),
        ForeignKey("profiles.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    version: Mapped[str] = mapped_column(String(32), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    published: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)


class ProfileRuleModel(Base):
    __tablename__ = "profile_rules"
    __table_args__ = (
        UniqueConstraint("profile_id", "version", "rule_id", name="uq_profile_rule"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    profile_id: Mapped[str] = mapped_column(
        String(128),
        ForeignKey("profiles.id", ondelete="CASCADE"),
        nullable=False,
    )
    version: Mapped[str] = mapped_column(String(32), nullable=False)
    rule_id: Mapped[str] = mapped_column(String(64), nullable=False)
    source: Mapped[str] = mapped_column(String(32), nullable=False, default="explicit")


class ProfileParameterModel(Base):
    __tablename__ = "profile_parameters"
    __table_args__ = (
        UniqueConstraint(
            "profile_id", "version", "rule_id", "name", name="uq_profile_parameter"
        ),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    profile_id: Mapped[str] = mapped_column(
        String(128),
        ForeignKey("profiles.id", ondelete="CASCADE"),
        nullable=False,
    )
    version: Mapped[str] = mapped_column(String(32), nullable=False)
    rule_id: Mapped[str] = mapped_column(String(64), nullable=False)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    value: Mapped[str] = mapped_column(Text, nullable=False)


class StandardReleaseModel(Base):
    __tablename__ = "standard_releases"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    release_id: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    version: Mapped[str] = mapped_column(String(32), nullable=False, unique=True)
    title: Mapped[str] = mapped_column(Text, nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="DRAFT")
    rule_ids: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    profile_ids: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    snapshot_id: Mapped[str | None] = mapped_column(String(64))
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)


class StandardSnapshotModel(Base):
    __tablename__ = "standard_snapshots"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    snapshot_id: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    release_version: Mapped[str] = mapped_column(String(32), nullable=False)
    rules: Mapped[str] = mapped_column(Text, nullable=False)
    profiles: Mapped[str] = mapped_column(Text, nullable=False)
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)


class StandardSnapshotRuleModel(Base):
    __tablename__ = "standard_snapshot_rules"
    __table_args__ = (
        UniqueConstraint("snapshot_id", "rule_id", name="uq_snapshot_rule"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    snapshot_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("standard_snapshots.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    rule_id: Mapped[str] = mapped_column(String(64), nullable=False)
    rule_version: Mapped[str] = mapped_column(String(32), nullable=False)


class StandardExceptionModel(Base):
    __tablename__ = "standard_exceptions"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    exception_id: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    rule_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("standard_rules.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    rule_version: Mapped[str] = mapped_column(String(32), nullable=False)
    scope: Mapped[str] = mapped_column(Text, nullable=False)
    project_id: Mapped[str | None] = mapped_column(String(255))
    profile_id: Mapped[str | None] = mapped_column(String(128))
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    evidence: Mapped[str] = mapped_column(Text, nullable=False, default="")
    risk_acceptance: Mapped[str] = mapped_column(Text, nullable=False, default="")
    approved_by: Mapped[str] = mapped_column(String(128), nullable=False, default="")
    compensating_controls: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="REQUESTED")
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime)
    review_at: Mapped[datetime | None] = mapped_column(DateTime)


class StandardMigrationModel(Base):
    __tablename__ = "standard_migrations"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    migration_id: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    from_standard: Mapped[str] = mapped_column(String(32), nullable=False)
    to_standard: Mapped[str] = mapped_column(String(32), nullable=False)
    manifest: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)


class GovernanceDiagnosticModel(Base):
    __tablename__ = "governance_diagnostics"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    level: Mapped[str] = mapped_column(String(32), nullable=False)
    code: Mapped[str] = mapped_column(String(64), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    target_type: Mapped[str | None] = mapped_column(String(32))
    target_id: Mapped[str | None] = mapped_column(String(255))
    meta: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)


class StandardsCompilerRunModel(Base):
    __tablename__ = "standards_compiler_runs"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    compiler_version: Mapped[str] = mapped_column(String(32), nullable=False)
    prompt_version: Mapped[str] = mapped_column(String(32), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    input_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    output_hash: Mapped[str | None] = mapped_column(String(64))
    counts: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    diagnostics: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    incremental: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    based_on_run_id: Mapped[str | None] = mapped_column(String(64))
    started_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime)


__all__ = [
    "RuleCandidateModel",
    "RuleCandidateVersionModel",
    "RuleCandidateSourceModel",
    "EvidenceAssessmentModel",
    "StandardRuleModel",
    "StandardRuleVersionModel",
    "RuleVerificationSpecModel",
    "RuleParameterModel",
    "RuleDependencyModel",
    "RuleConflictModel",
    "RuleReviewModel",
    "ProfileModel",
    "ProfileVersionModel",
    "ProfileRuleModel",
    "ProfileParameterModel",
    "StandardReleaseModel",
    "StandardSnapshotModel",
    "StandardSnapshotRuleModel",
    "StandardExceptionModel",
    "StandardMigrationModel",
    "GovernanceDiagnosticModel",
    "StandardsCompilerRunModel",
]
