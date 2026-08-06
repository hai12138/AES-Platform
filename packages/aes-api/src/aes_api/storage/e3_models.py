"""SQLAlchemy models for S13 E3 generic tables (created by 0015)."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from aes_storage.models.base import Base


class AgentHostModel(Base):
    __tablename__ = "agent_hosts"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    host_type: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    adapter_version: Mapped[str] = mapped_column(String(32), nullable=False, default="")
    display_name: Mapped[str] = mapped_column(String(128), nullable=False, default="")
    enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    payload: Mapped[str] = mapped_column(Text, nullable=False, default="{}")


class AgentHostConfigurationModel(Base):
    __tablename__ = "agent_host_configurations"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    host_type: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    configuration_ref: Mapped[str] = mapped_column(Text, nullable=False, default="")
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="UNCONFIGURED")
    capabilities_snapshot: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    payload: Mapped[str] = mapped_column(Text, nullable=False, default="{}")


class ModelProviderModel(Base):
    __tablename__ = "model_providers"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    provider_type: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    adapter_version: Mapped[str] = mapped_column(String(32), nullable=False, default="")
    display_name: Mapped[str] = mapped_column(String(128), nullable=False, default="")
    enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    payload: Mapped[str] = mapped_column(Text, nullable=False, default="{}")


class ModelProviderConfigurationModel(Base):
    __tablename__ = "model_provider_configurations"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    provider_type: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    profile_id: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    base_url: Mapped[str] = mapped_column(Text, nullable=False, default="")
    model: Mapped[str] = mapped_column(String(128), nullable=False, default="")
    secret_ref: Mapped[str] = mapped_column(String(128), nullable=False, default="")
    request_timeout: Mapped[int] = mapped_column(Integer, nullable=False, default=30)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="UNCONFIGURED")
    payload: Mapped[str] = mapped_column(Text, nullable=False, default="{}")


class ProviderProfileModel(Base):
    __tablename__ = "provider_profiles"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    profile_id: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    adapter_type: Mapped[str] = mapped_column(String(64), nullable=False)
    display_name: Mapped[str] = mapped_column(String(128), nullable=False, default="")
    default_base_url: Mapped[str] = mapped_column(Text, nullable=False, default="")
    supported_models: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    payload: Mapped[str] = mapped_column(Text, nullable=False, default="{}")


class ProviderConnectionModel(Base):
    """A model-service CONNECTION: one instance of a provider adapter.

    The old model_provider_configurations table keeps a single config per
    provider_type as the legacy fallback; provider_connections is the primary,
    multi-instance model-service management surface (0019).
    """

    __tablename__ = "provider_connections"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    connection_id: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    provider_type: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    profile_id: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    base_url: Mapped[str] = mapped_column(Text, nullable=False, default="")
    model: Mapped[str] = mapped_column(String(128), nullable=False, default="")
    secret_ref: Mapped[str] = mapped_column(String(128), nullable=False, default="")
    request_timeout: Mapped[int] = mapped_column(Integer, nullable=False, default=30)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="UNCONFIGURED")
    enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    is_default: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    # Model-usage role: planning | review | coding | any
    purpose: Mapped[str] = mapped_column(String(32), nullable=False, default="any")
    # An explicitly "allowed untested" connection counts as configured for
    # first-run onboarding even before a successful connection test (0020).
    allow_untested: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    last_test_result: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    payload: Mapped[str] = mapped_column(Text, nullable=False, default="{}")


class ExecutionProfileModel(Base):
    __tablename__ = "execution_profiles"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    profile_id: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    host_type: Mapped[str] = mapped_column(String(64), nullable=False)
    provider_type: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    provider_profile: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    provider_connection_id: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    model: Mapped[str] = mapped_column(String(128), nullable=False, default="")
    provider_control_mode: Mapped[str] = mapped_column(String(16), nullable=False, default="HOST_MANAGED")
    max_model_requests: Mapped[int] = mapped_column(Integer, nullable=False, default=20)
    allow_paid_overage: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    # Editable + versioned (0020): enabled flag and a bump-on-edit version.
    enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    updated_at: Mapped[datetime | None] = mapped_column(DateTime)
    policy: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)


class TaskModel(Base):
    __tablename__ = "tasks"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    task_id: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    project_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    goal: Mapped[str] = mapped_column(Text, nullable=False, default="")
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="DRAFT")
    # Per-task file scope / test command chosen at creation (0016).
    files_allowed: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    files_forbidden: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    test_command: Mapped[str] = mapped_column(Text, nullable=False, default="")
    # Governance fields (0017): acceptance criteria + max repair rounds.
    acceptance_criteria: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    max_rounds: Mapped[int] = mapped_column(Integer, nullable=False, default=3)
    # Lifecycle (0020): archive/void states + the origin task for a clone.
    archived: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    voided: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    void_reason: Mapped[str] = mapped_column(Text, nullable=False, default="")
    parent_task_id: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)


class TaskPlanModel(Base):
    __tablename__ = "task_plans"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    plan_id: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    task_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("tasks.task_id", ondelete="CASCADE"), nullable=False, index=True
    )
    goal: Mapped[str] = mapped_column(Text, nullable=False, default="")
    assumptions: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    steps: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    files_allowed: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    files_forbidden: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    test_command: Mapped[str] = mapped_column(Text, nullable=False, default="")
    risk_level: Mapped[str] = mapped_column(String(16), nullable=False, default="MEDIUM")
    estimated_model_requests: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    rollback_strategy: Mapped[str] = mapped_column(Text, nullable=False, default="")
    policy: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="DRAFT")
    approved_at: Mapped[datetime | None] = mapped_column(DateTime)
    approved_by: Mapped[str] = mapped_column(String(64), nullable=False, default="")


class TaskRunModel(Base):
    __tablename__ = "task_runs"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    run_id: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    task_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("tasks.task_id", ondelete="CASCADE"), nullable=False, index=True
    )
    plan_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("task_plans.plan_id", ondelete="CASCADE"), nullable=False, index=True
    )
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="PLANNED")
    project_path: Mapped[str] = mapped_column(Text, nullable=False, default="")
    baseline_commit: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    baseline_hashes: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    host_type: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    provider_type: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    provider_profile: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    provider_control_mode: Mapped[str] = mapped_column(String(16), nullable=False, default="HOST_MANAGED")
    requested_model: Mapped[str] = mapped_column(String(128), nullable=False, default="")
    reported_model: Mapped[str] = mapped_column(String(128), nullable=False, default="")
    model_request_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    policy_violation: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    diff_summary: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    # Frozen execution-profile snapshot + preflight results (0020): later
    # profile edits never change running/historical tasks.
    profile_snapshot: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    preflight: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    # Lifecycle metadata (0020).
    cancelled_reason: Mapped[str] = mapped_column(Text, nullable=False, default="")
    cancelled_by: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    voided: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    void_reason: Mapped[str] = mapped_column(Text, nullable=False, default="")
    voided_by: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    voided_at: Mapped[datetime | None] = mapped_column(DateTime)
    started_at: Mapped[datetime | None] = mapped_column(DateTime)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime)
    payload: Mapped[str] = mapped_column(Text, nullable=False, default="{}")


class TaskEventModel(Base):
    __tablename__ = "task_events"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    run_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("task_runs.run_id", ondelete="CASCADE"), nullable=False, index=True
    )
    sequence: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    event_type: Mapped[str] = mapped_column(String(64), nullable=False)
    category: Mapped[str] = mapped_column(String(32), nullable=False, default="SYSTEM")
    phase: Mapped[str] = mapped_column(String(32), nullable=False, default="")
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="")
    message: Mapped[str] = mapped_column(Text, nullable=False, default="")
    source: Mapped[str] = mapped_column(String(32), nullable=False, default="aes")
    raw_reference: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    event_metadata: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    timestamp: Mapped[datetime] = mapped_column(DateTime, nullable=False)


class TaskArtifactModel(Base):
    __tablename__ = "task_artifacts"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    run_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("task_runs.run_id", ondelete="CASCADE"), nullable=False, index=True
    )
    artifact_type: Mapped[str] = mapped_column(String(16), nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    content: Mapped[str] = mapped_column(Text, nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)


class TaskTestResultModel(Base):
    __tablename__ = "task_test_results"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    run_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("task_runs.run_id", ondelete="CASCADE"), nullable=False, index=True
    )
    command: Mapped[str] = mapped_column(Text, nullable=False, default="")
    exit_code: Mapped[int | None] = mapped_column(Integer)
    passed: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    failed: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    skipped: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    stdout: Mapped[str] = mapped_column(Text, nullable=False, default="")
    stderr: Mapped[str] = mapped_column(Text, nullable=False, default="")
    # AES-independent test-execution evidence (0018): where it ran, against
    # which tree, whether it timed out, and a post-run workspace snapshot.
    working_directory: Mapped[str] = mapped_column(Text, nullable=False, default="")
    tree_ref: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    timed_out: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    snapshot: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    # "primary" = the task's test command; "evidence" = a per-criterion
    # evidence command bound to an acceptance criterion.
    kind: Mapped[str] = mapped_column(String(16), nullable=False, default="primary")
    # Packaged test-executor resolution (0019): the original command, the
    # resolved command, the resolved interpreter path and its provenance.
    resolved_command: Mapped[str] = mapped_column(Text, nullable=False, default="")
    python_path: Mapped[str] = mapped_column(Text, nullable=False, default="")
    env_source: Mapped[str] = mapped_column(String(32), nullable=False, default="")
    started_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime)


class TaskReviewModel(Base):
    __tablename__ = "task_reviews"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    run_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("task_runs.run_id", ondelete="CASCADE"), nullable=False, unique=True, index=True
    )
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    checks: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    detail: Mapped[str] = mapped_column(Text, nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)


class TaskDecisionModel(Base):
    __tablename__ = "task_decisions"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    run_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("task_runs.run_id", ondelete="CASCADE"), nullable=False, index=True
    )
    decision: Mapped[str] = mapped_column(String(16), nullable=False)
    note: Mapped[str] = mapped_column(Text, nullable=False, default="")
    decided_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
