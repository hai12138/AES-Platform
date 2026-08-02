"""SQLAlchemy models for S9 evaluation tables (created by 0009)."""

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


class EvaluationDatasetModel(Base):
    __tablename__ = "evaluation_datasets"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    dataset_id: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    current_version: Mapped[str] = mapped_column(String(32), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)


class EvaluationDatasetVersionModel(Base):
    __tablename__ = "evaluation_dataset_versions"
    __table_args__ = (
        UniqueConstraint("dataset_id", "version", name="uq_eval_dataset_version"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    dataset_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("evaluation_datasets.dataset_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    version: Mapped[str] = mapped_column(String(32), nullable=False)
    payload: Mapped[str] = mapped_column(Text, nullable=False)
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)


class EvaluationCaseModel(Base):
    __tablename__ = "evaluation_cases"
    __table_args__ = (
        UniqueConstraint("dataset_id", "version", "case_id", name="uq_eval_case"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    dataset_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("evaluation_datasets.dataset_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    version: Mapped[str] = mapped_column(String(32), nullable=False)
    case_id: Mapped[str] = mapped_column(String(128), nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    category: Mapped[str] = mapped_column(String(32), nullable=False)
    payload: Mapped[str] = mapped_column(Text, nullable=False)


class EvaluationCaseExpectationModel(Base):
    __tablename__ = "evaluation_case_expectations"
    __table_args__ = (
        UniqueConstraint("case_id", "kind", "value", name="uq_eval_case_expectation"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    case_id: Mapped[str] = mapped_column(
        String(128),
        ForeignKey("evaluation_cases.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    kind: Mapped[str] = mapped_column(String(32), nullable=False)
    value: Mapped[str] = mapped_column(Text, nullable=False)


class RuntimeConfigurationModel(Base):
    __tablename__ = "runtime_configurations"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    config_version: Mapped[str] = mapped_column(String(32), nullable=False, unique=True)
    payload: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)


class RuntimeAdapterRegistryModel(Base):
    __tablename__ = "runtime_adapter_registry"
    __table_args__ = (
        UniqueConstraint("adapter_id", "version", name="uq_runtime_adapter_version"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    adapter_id: Mapped[str] = mapped_column(String(64), nullable=False)
    version: Mapped[str] = mapped_column(String(32), nullable=False)
    manifest: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)


class EvaluationApprovalModel(Base):
    __tablename__ = "evaluation_approvals"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    approval_id: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    plan_id: Mapped[str] = mapped_column(String(64), nullable=False)
    project_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    project_fingerprint: Mapped[str] = mapped_column(String(64), nullable=False)
    dataset_id: Mapped[str] = mapped_column(String(64), nullable=False)
    dataset_version: Mapped[str] = mapped_column(String(32), nullable=False)
    runtime_config_version: Mapped[str] = mapped_column(String(32), nullable=False)
    operation: Mapped[str] = mapped_column(String(64), nullable=False)
    scope: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="PENDING")
    requested_by: Mapped[str] = mapped_column(String(64), nullable=False, default="cli")
    requested_at: Mapped[str] = mapped_column(String(64), nullable=False)
    approved_at: Mapped[str | None] = mapped_column(String(64))
    expires_at: Mapped[str] = mapped_column(String(64), nullable=False)
    decision: Mapped[str] = mapped_column(String(16), nullable=False, default="")
    reason: Mapped[str] = mapped_column(Text, nullable=False, default="")
    approved_by: Mapped[str] = mapped_column(String(64), nullable=False, default="")


class EvaluationEnvironmentModel(Base):
    __tablename__ = "evaluation_environments"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    environment_fingerprint: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    execution_mode: Mapped[str] = mapped_column(String(32), nullable=False)
    os: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    python_version: Mapped[str] = mapped_column(String(32), nullable=False, default="")
    isolation_limited: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)


class EvaluationRunModel(Base):
    __tablename__ = "evaluation_runs"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    evaluation_run_id: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    project_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    project_fingerprint: Mapped[str] = mapped_column(String(64), nullable=False)
    standard_snapshot: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    profile_snapshots: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    dataset_id: Mapped[str] = mapped_column(String(64), nullable=False)
    dataset_version: Mapped[str] = mapped_column(String(32), nullable=False)
    runtime_config_version: Mapped[str] = mapped_column(String(32), nullable=False)
    runtime_adapter: Mapped[str] = mapped_column(String(64), nullable=False)
    approval_ids: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    environment_fingerprint: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    started_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="RUNNING")
    case_counts: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    gate_summary: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    artifact_refs: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    trace_completeness: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    deterministic_score: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    semantic_review_summary: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False)


class EvaluationCaseRunModel(Base):
    __tablename__ = "evaluation_case_runs"
    __table_args__ = (
        UniqueConstraint("evaluation_run_id", "case_id", name="uq_eval_case_run"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    evaluation_run_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("evaluation_runs.evaluation_run_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    case_run_id: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    case_id: Mapped[str] = mapped_column(String(128), nullable=False)
    category: Mapped[str] = mapped_column(String(32), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    exit_code: Mapped[int | None] = mapped_column(Integer)
    started_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime)
    duration_ms: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    trace_completeness: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    observations: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    payload: Mapped[str] = mapped_column(Text, nullable=False, default="{}")


class EvaluationTraceEventModel(Base):
    __tablename__ = "evaluation_trace_events"
    __table_args__ = (
        UniqueConstraint("case_run_id", "sequence", name="uq_eval_trace_event"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    evaluation_run_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("evaluation_runs.evaluation_run_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    case_run_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("evaluation_case_runs.case_run_id", ondelete="CASCADE"),
        nullable=False,
    )
    event_id: Mapped[str] = mapped_column(String(64), nullable=False)
    sequence: Mapped[int] = mapped_column(Integer, nullable=False)
    event_type: Mapped[str] = mapped_column(String(32), nullable=False)
    actor: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    operation: Mapped[str] = mapped_column(String(128), nullable=False, default="")
    input_summary: Mapped[str] = mapped_column(Text, nullable=False, default="")
    output_summary: Mapped[str] = mapped_column(Text, nullable=False, default="")
    duration_ms: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="ok")
    correlation_id: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    parent_event_id: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    artifact_refs: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    redaction: Mapped[str] = mapped_column(Text, nullable=False, default="")
    timestamp: Mapped[str] = mapped_column(String(64), nullable=False)


class EvaluationToolCallModel(Base):
    __tablename__ = "evaluation_tool_calls"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    case_run_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("evaluation_case_runs.case_run_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    tool: Mapped[str] = mapped_column(String(128), nullable=False)
    arguments: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    result: Mapped[str] = mapped_column(Text, nullable=False, default="")
    retryable: Mapped[bool | None] = mapped_column(Boolean)
    duration_ms: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)


class EvaluationRetrievalEventModel(Base):
    __tablename__ = "evaluation_retrieval_events"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    case_run_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("evaluation_case_runs.case_run_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    query: Mapped[str] = mapped_column(Text, nullable=False, default="")
    source: Mapped[str] = mapped_column(Text, nullable=False, default="")
    score: Mapped[float | None] = mapped_column(Float)


class EvaluationStateSnapshotModel(Base):
    __tablename__ = "evaluation_state_snapshots"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    case_run_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("evaluation_case_runs.case_run_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    phase: Mapped[str] = mapped_column(String(16), nullable=False)
    state: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    state_hash: Mapped[str] = mapped_column(String(64), nullable=False)


class EvaluationMetricModel(Base):
    __tablename__ = "evaluation_metrics"
    __table_args__ = (
        UniqueConstraint("case_run_id", "metric_id", name="uq_eval_metric"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    case_run_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("evaluation_case_runs.case_run_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    metric_id: Mapped[str] = mapped_column(String(64), nullable=False)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    value: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    unit: Mapped[str] = mapped_column(String(32), nullable=False, default="")
    available: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    source: Mapped[str] = mapped_column(String(32), nullable=False, default="collector")


class EvaluationScoreModel(Base):
    __tablename__ = "evaluation_scores"
    __table_args__ = (
        UniqueConstraint("case_run_id", "scorer_id", name="uq_eval_score"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    case_run_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("evaluation_case_runs.case_run_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    scorer_id: Mapped[str] = mapped_column(String(64), nullable=False)
    version: Mapped[str] = mapped_column(String(32), nullable=False)
    score: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    passed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    evidence: Mapped[str] = mapped_column(Text, nullable=False, default="")
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="SCORED")


class EvaluationGateModel(Base):
    __tablename__ = "evaluation_gates"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    case_run_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("evaluation_case_runs.case_run_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    gate_id: Mapped[str] = mapped_column(String(64), nullable=False)
    gate_type: Mapped[str] = mapped_column(String(32), nullable=False)


class EvaluationGateResultModel(Base):
    __tablename__ = "evaluation_gate_results"
    __table_args__ = (
        UniqueConstraint("case_run_id", "gate_id", name="uq_eval_gate_result"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    case_run_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("evaluation_case_runs.case_run_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    gate_id: Mapped[str] = mapped_column(String(64), nullable=False)
    gate_type: Mapped[str] = mapped_column(String(32), nullable=False)
    metric_id: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    passed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    blocking: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    reason: Mapped[str] = mapped_column(Text, nullable=False, default="")


class SemanticReviewModel(Base):
    __tablename__ = "semantic_reviews"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    review_id: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    case_run_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("evaluation_case_runs.case_run_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    reviewer_provider: Mapped[str] = mapped_column(String(64), nullable=False)
    model: Mapped[str] = mapped_column(String(128), nullable=False, default="")
    prompt_version: Mapped[str] = mapped_column(String(32), nullable=False)
    rubric_version: Mapped[str] = mapped_column(String(32), nullable=False)
    dimensions: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    score: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    confidence: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    evidence_refs: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    concerns: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    counterarguments: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    status: Mapped[str] = mapped_column(String(32), nullable=False)


class RuntimeFindingModel(Base):
    __tablename__ = "runtime_findings"
    __table_args__ = (
        UniqueConstraint(
            "evaluation_run_id", "runtime_finding_id", name="uq_runtime_finding"
        ),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    evaluation_run_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("evaluation_runs.evaluation_run_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    runtime_finding_id: Mapped[str] = mapped_column(String(64), nullable=False)
    case_run_id: Mapped[str] = mapped_column(String(64), nullable=False)
    rule_id: Mapped[str] = mapped_column(String(64), nullable=False)
    rule_version: Mapped[str] = mapped_column(String(32), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    severity: Mapped[str] = mapped_column(String(16), nullable=False)
    confidence: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    title: Mapped[str] = mapped_column(Text, nullable=False, default="")
    message: Mapped[str] = mapped_column(Text, nullable=False, default="")
    trace_events: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    artifacts: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    metrics: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    gate_results: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    risk: Mapped[str] = mapped_column(Text, nullable=False, default="")
    remediation: Mapped[str] = mapped_column(Text, nullable=False, default="")
    detected_at: Mapped[str] = mapped_column(String(64), nullable=False)


class EvaluationArtifactModel(Base):
    __tablename__ = "evaluation_artifacts"
    __table_args__ = (
        UniqueConstraint("case_run_id", "name", name="uq_eval_artifact"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    case_run_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("evaluation_case_runs.case_run_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    mime: Mapped[str] = mapped_column(String(64), nullable=False, default="text/plain")
    size: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    local_path: Mapped[str] = mapped_column(Text, nullable=False, default="")
    sensitive: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)


class EvaluationReportModel(Base):
    __tablename__ = "evaluation_reports"
    __table_args__ = (
        UniqueConstraint("evaluation_run_id", "format", name="uq_eval_report_format"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    evaluation_run_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("evaluation_runs.evaluation_run_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    format: Mapped[str] = mapped_column(String(16), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)


class EvaluationComparisonModel(Base):
    __tablename__ = "evaluation_comparisons"
    __table_args__ = (
        UniqueConstraint("old_run_id", "new_run_id", name="uq_eval_comparison"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    old_run_id: Mapped[str] = mapped_column(String(64), nullable=False)
    new_run_id: Mapped[str] = mapped_column(String(64), nullable=False)
    payload: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)


class EvaluationDiagnosticModel(Base):
    __tablename__ = "evaluation_diagnostics"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    evaluation_run_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("evaluation_runs.evaluation_run_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    case_run_id: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    level: Mapped[str] = mapped_column(String(16), nullable=False, default="WARN")
    code: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    message: Mapped[str] = mapped_column(Text, nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
