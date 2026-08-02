"""SQLAlchemy models for the S5 experiment tables (created by 0005)."""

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


class ExperimentCandidateModel(Base):
    __tablename__ = "experiment_candidates"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    experiment_id: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    compile_run_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("compile_runs.id", ondelete="CASCADE"),
        nullable=False,
    )
    source_snapshot_id: Mapped[str] = mapped_column(
        String(255),
        ForeignKey("source_snapshots.id", ondelete="CASCADE"),
        nullable=False,
    )
    source_file: Mapped[str] = mapped_column(Text, nullable=False, default="")
    title: Mapped[str] = mapped_column(Text, nullable=False)
    chapter: Mapped[str] = mapped_column(Text, nullable=False, default="")
    experiment_number: Mapped[str | None] = mapped_column(String(64))
    declaration_block_ids: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    purpose: Mapped[str] = mapped_column(Text, nullable=False, default="")
    steps: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    metrics: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    gates: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    environment_notes: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    external_repository: Mapped[str | None] = mapped_column(Text)
    external_commit: Mapped[str | None] = mapped_column(String(40))
    missing_fields: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    registry_status: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    risk_level: Mapped[str] = mapped_column(String(16), nullable=False, default="LOW")
    upstream: Mapped[str] = mapped_column(Text, nullable=False, default="null")
    dedup_key: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)


class ExperimentModel(Base):
    __tablename__ = "experiments"

    id: Mapped[str] = mapped_column(String(128), primary_key=True)
    title: Mapped[str] = mapped_column(Text, nullable=False)
    chapter: Mapped[str] = mapped_column(Text, nullable=False, default="")
    source_snapshot_id: Mapped[str] = mapped_column(
        String(255),
        ForeignKey("source_snapshots.id", ondelete="CASCADE"),
        nullable=False,
    )
    source_path: Mapped[str] = mapped_column(Text, nullable=False, default="")
    experiment_type: Mapped[str] = mapped_column(String(32), nullable=False, default="READING_ONLY")
    registry_status: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    preparation_status: Mapped[str] = mapped_column(String(32), nullable=False, default="NOT_PREPARED")
    risk_level: Mapped[str] = mapped_column(String(16), nullable=False, default="LOW")
    upstream_declared_status: Mapped[str | None] = mapped_column(String(64))
    upstream_status_raw: Mapped[str | None] = mapped_column(Text)
    latest_result: Mapped[str | None] = mapped_column(String(32))
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)


class ExperimentVersionModel(Base):
    __tablename__ = "experiment_versions"
    __table_args__ = (
        UniqueConstraint("experiment_id", "version", name="uq_experiment_version"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    experiment_id: Mapped[str] = mapped_column(
        String(128),
        ForeignKey("experiments.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    manifest: Mapped[str] = mapped_column(Text, nullable=False)
    manifest_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    supersedes_version: Mapped[int | None] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)


class ExperimentSourceModel(Base):
    __tablename__ = "experiment_sources"
    __table_args__ = (
        UniqueConstraint("experiment_id", "source_block_id", name="uq_experiment_source_block"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    experiment_id: Mapped[str] = mapped_column(
        String(128),
        ForeignKey("experiments.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    compile_run_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("compile_runs.id", ondelete="CASCADE"),
        nullable=False,
    )
    source_snapshot_id: Mapped[str] = mapped_column(
        String(255),
        ForeignKey("source_snapshots.id", ondelete="CASCADE"),
        nullable=False,
    )
    source_block_id: Mapped[str] = mapped_column(
        String(255),
        ForeignKey("source_blocks.id", ondelete="CASCADE"),
        nullable=False,
    )
    declaration_id: Mapped[str | None] = mapped_column(String(128))
    role: Mapped[str] = mapped_column(String(32), nullable=False, default="PRIMARY")
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)


class ExperimentDependencyModel(Base):
    __tablename__ = "experiment_dependencies"
    __table_args__ = (
        UniqueConstraint(
            "experiment_id",
            "manifest_version",
            "dependency_name",
            "kind",
            name="uq_experiment_dependency",
        ),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    experiment_id: Mapped[str] = mapped_column(
        String(128),
        ForeignKey("experiments.id", ondelete="CASCADE"),
        nullable=False,
    )
    manifest_version: Mapped[int] = mapped_column(Integer, nullable=False)
    dependency_name: Mapped[str] = mapped_column(String(255), nullable=False)
    version_spec: Mapped[str | None] = mapped_column(String(128))
    kind: Mapped[str] = mapped_column(String(32), nullable=False, default="python_package")
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)


class ExperimentExternalRepositoryModel(Base):
    __tablename__ = "experiment_external_repositories"
    __table_args__ = (
        UniqueConstraint(
            "experiment_id",
            "manifest_version",
            "repository_url",
            name="uq_experiment_external_repo",
        ),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    experiment_id: Mapped[str] = mapped_column(
        String(128),
        ForeignKey("experiments.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    manifest_version: Mapped[int] = mapped_column(Integer, nullable=False)
    repository_url: Mapped[str] = mapped_column(Text, nullable=False)
    commit_sha: Mapped[str | None] = mapped_column(String(40))
    license_id: Mapped[str | None] = mapped_column(String(128))
    license_review_required: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="REGISTERED")
    risk: Mapped[str] = mapped_column(String(16), nullable=False, default="LOW")
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)


class ExperimentReviewModel(Base):
    __tablename__ = "experiment_reviews"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    experiment_id: Mapped[str | None] = mapped_column(
        String(128),
        ForeignKey("experiments.id", ondelete="SET NULL"),
        index=True,
    )
    candidate_id: Mapped[str | None] = mapped_column(
        String(64),
        ForeignKey("experiment_candidates.id", ondelete="SET NULL"),
    )
    decision: Mapped[str] = mapped_column(String(32), nullable=False)
    reviewer_type: Mapped[str] = mapped_column(String(32), nullable=False, default="HUMAN")
    reviewer_id: Mapped[str] = mapped_column(String(128), nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    rule_id: Mapped[str | None] = mapped_column(String(128))
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)


class ExperimentApprovalModel(Base):
    __tablename__ = "experiment_approvals"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    experiment_id: Mapped[str] = mapped_column(
        String(128),
        ForeignKey("experiments.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    manifest_version: Mapped[int] = mapped_column(Integer, nullable=False)
    operation: Mapped[str] = mapped_column(String(64), nullable=False)
    scope: Mapped[str] = mapped_column(Text, nullable=False, default="")
    decision: Mapped[str] = mapped_column(String(32), nullable=False, default="PENDING")
    reason: Mapped[str] = mapped_column(Text, nullable=False, default="")
    approver: Mapped[str] = mapped_column(String(128), nullable=False, default="human")
    requested_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    approved_at: Mapped[datetime | None] = mapped_column(DateTime)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime)


class ExperimentEnvironmentModel(Base):
    __tablename__ = "experiment_environments"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    environment_id: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    fingerprint: Mapped[str] = mapped_column(Text, nullable=False)
    fingerprint_hash: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)


class ExperimentRunModel(Base):
    __tablename__ = "experiment_runs"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    experiment_id: Mapped[str] = mapped_column(
        String(128),
        ForeignKey("experiments.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    manifest_version: Mapped[int] = mapped_column(Integer, nullable=False)
    source_snapshot_id: Mapped[str] = mapped_column(
        String(255),
        ForeignKey("source_snapshots.id", ondelete="CASCADE"),
        nullable=False,
    )
    source_commit: Mapped[str | None] = mapped_column(String(40))
    runner_id: Mapped[str] = mapped_column(String(128), nullable=False)
    runner_version: Mapped[str] = mapped_column(String(32), nullable=False)
    harness_version: Mapped[str] = mapped_column(String(32), nullable=False)
    workspace_id: Mapped[str] = mapped_column(String(128), nullable=False)
    approval_ids: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    environment_id: Mapped[str | None] = mapped_column(
        String(64),
        ForeignKey("experiment_environments.id", ondelete="SET NULL"),
    )
    status: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    started_at: Mapped[datetime | None] = mapped_column(DateTime)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime)
    exit_code: Mapped[int | None] = mapped_column(Integer)
    termination_reason: Mapped[str | None] = mapped_column(String(64))
    resource_usage: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    error: Mapped[str | None] = mapped_column(Text)
    stdout_artifact: Mapped[str | None] = mapped_column(String(128))
    stderr_artifact: Mapped[str | None] = mapped_column(String(128))
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)


class ExperimentResultModel(Base):
    __tablename__ = "experiment_results"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    run_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("experiment_runs.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
    )
    experiment_id: Mapped[str] = mapped_column(
        String(128),
        ForeignKey("experiments.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    status: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    environment_id: Mapped[str | None] = mapped_column(
        String(64),
        ForeignKey("experiment_environments.id", ondelete="SET NULL"),
    )
    runner_version: Mapped[str] = mapped_column(String(32), nullable=False)
    started_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    finished_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    exit_code: Mapped[int | None] = mapped_column(Integer)
    summary: Mapped[str] = mapped_column(Text, nullable=False, default="")
    supersedes_result_id: Mapped[str | None] = mapped_column(
        String(64),
        ForeignKey("experiment_results.id", ondelete="SET NULL"),
    )
    review_status: Mapped[str] = mapped_column(String(32), nullable=False, default="NONE")
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)


class ExperimentMetricModel(Base):
    __tablename__ = "experiment_metrics"
    __table_args__ = (UniqueConstraint("run_id", "metric_id", name="uq_experiment_metric"),)

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    run_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("experiment_runs.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    result_id: Mapped[str | None] = mapped_column(
        String(64),
        ForeignKey("experiment_results.id", ondelete="CASCADE"),
    )
    metric_id: Mapped[str] = mapped_column(String(128), nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    value: Mapped[str] = mapped_column(Text, nullable=False)
    unit: Mapped[str | None] = mapped_column(String(64))
    aggregation: Mapped[str] = mapped_column(String(32), nullable=False, default="scalar")
    source: Mapped[str] = mapped_column(String(64), nullable=False, default="runner")
    collector: Mapped[str] = mapped_column(String(64), nullable=False, default="process")
    validity: Mapped[str] = mapped_column(String(32), nullable=False, default="valid")


class ExperimentGateModel(Base):
    __tablename__ = "experiment_gates"
    __table_args__ = (
        UniqueConstraint(
            "experiment_id",
            "manifest_version",
            "gate_id",
            name="uq_experiment_gate_def",
        ),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    experiment_id: Mapped[str] = mapped_column(
        String(128),
        ForeignKey("experiments.id", ondelete="CASCADE"),
        nullable=False,
    )
    manifest_version: Mapped[int] = mapped_column(Integer, nullable=False)
    gate_id: Mapped[str] = mapped_column(String(128), nullable=False)
    gate_type: Mapped[str] = mapped_column(String(32), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    metric_id: Mapped[str | None] = mapped_column(String(128))
    expected: Mapped[str] = mapped_column(Text, nullable=False, default="null")
    operator: Mapped[str | None] = mapped_column(String(8))
    min_value: Mapped[float | None] = mapped_column(Float)
    max_value: Mapped[float | None] = mapped_column(Float)
    allowed_values: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    blocking: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    check: Mapped[str] = mapped_column(Text, nullable=False, default="")
    custom_check_id: Mapped[str | None] = mapped_column(String(128))


class ExperimentGateResultModel(Base):
    __tablename__ = "experiment_gate_results"
    __table_args__ = (
        UniqueConstraint("run_id", "gate_id", name="uq_experiment_gate_result"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    run_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("experiment_runs.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    result_id: Mapped[str | None] = mapped_column(
        String(64),
        ForeignKey("experiment_results.id", ondelete="CASCADE"),
    )
    gate_id: Mapped[str] = mapped_column(String(128), nullable=False)
    metric_id: Mapped[str | None] = mapped_column(String(128))
    operator: Mapped[str | None] = mapped_column(String(8))
    expected: Mapped[str] = mapped_column(Text, nullable=False, default="null")
    actual: Mapped[str] = mapped_column(Text, nullable=False, default="null")
    passed: Mapped[bool] = mapped_column(Boolean, nullable=False)
    blocking: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    reason: Mapped[str] = mapped_column(Text, nullable=False, default="")


class ExperimentArtifactModel(Base):
    __tablename__ = "experiment_artifacts"
    __table_args__ = (
        UniqueConstraint("run_id", "artifact_id", name="uq_experiment_artifact"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    run_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("experiment_runs.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    result_id: Mapped[str | None] = mapped_column(
        String(64),
        ForeignKey("experiment_results.id", ondelete="CASCADE"),
    )
    artifact_id: Mapped[str] = mapped_column(String(128), nullable=False)
    artifact_type: Mapped[str] = mapped_column(String(32), nullable=False)
    filename: Mapped[str] = mapped_column(Text, nullable=False)
    mime: Mapped[str] = mapped_column(String(128), nullable=False, default="application/octet-stream")
    size: Mapped[int] = mapped_column(Integer, nullable=False)
    sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    generated_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    producer: Mapped[str] = mapped_column(String(128), nullable=False, default="harness")
    sensitive: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    retention: Mapped[str] = mapped_column(String(32), nullable=False, default="stage")
    local_path: Mapped[str] = mapped_column(Text, nullable=False, default="")
    complete: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)


class ExperimentDiagnosticModel(Base):
    __tablename__ = "experiment_diagnostics"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    run_id: Mapped[str | None] = mapped_column(
        String(64),
        ForeignKey("experiment_runs.id", ondelete="CASCADE"),
        index=True,
    )
    experiment_id: Mapped[str | None] = mapped_column(
        String(128),
        ForeignKey("experiments.id", ondelete="CASCADE"),
        index=True,
    )
    level: Mapped[str] = mapped_column(String(32), nullable=False)
    code: Mapped[str] = mapped_column(String(64), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    meta: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)


class RunnerRegistryModel(Base):
    __tablename__ = "runner_registry"

    runner_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    runner_version: Mapped[str] = mapped_column(String(32), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    execution_modes: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    risk_levels: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    config: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    updated_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)


__all__ = [
    "ExperimentCandidateModel",
    "ExperimentModel",
    "ExperimentVersionModel",
    "ExperimentSourceModel",
    "ExperimentDependencyModel",
    "ExperimentExternalRepositoryModel",
    "ExperimentReviewModel",
    "ExperimentApprovalModel",
    "ExperimentEnvironmentModel",
    "ExperimentRunModel",
    "ExperimentResultModel",
    "ExperimentMetricModel",
    "ExperimentGateModel",
    "ExperimentGateResultModel",
    "ExperimentArtifactModel",
    "ExperimentDiagnosticModel",
    "RunnerRegistryModel",
]
