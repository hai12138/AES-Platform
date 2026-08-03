"""SQLAlchemy models for the S12 project/migration tables (migration 0012)."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from aes_storage.models.base import Base


class ProjectIntentModel(Base):
    __tablename__ = "project_intents"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    intent_id: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    project_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    current_version: Mapped[str] = mapped_column(String(32), nullable=False)
    project_type: Mapped[str] = mapped_column(String(32), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="DRAFT")
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)


class ProjectIntentVersionModel(Base):
    __tablename__ = "project_intent_versions"
    __table_args__ = (
        UniqueConstraint("intent_id", "version", name="uq_project_intent_version"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    intent_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("project_intents.intent_id", ondelete="CASCADE"),
        nullable=False, index=True,
    )
    version: Mapped[str] = mapped_column(String(32), nullable=False)
    payload: Mapped[str] = mapped_column(Text, nullable=False)
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)


class ProjectBlueprintModel(Base):
    __tablename__ = "project_blueprints"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    blueprint_id: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    project_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    intent_id: Mapped[str] = mapped_column(String(64), nullable=False)
    current_version: Mapped[str] = mapped_column(String(32), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="DRAFT")
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)


class ProjectBlueprintVersionModel(Base):
    __tablename__ = "project_blueprint_versions"
    __table_args__ = (
        UniqueConstraint("blueprint_id", "version", name="uq_project_blueprint_version"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    blueprint_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("project_blueprints.blueprint_id", ondelete="CASCADE"),
        nullable=False, index=True,
    )
    version: Mapped[str] = mapped_column(String(32), nullable=False)
    payload: Mapped[str] = mapped_column(Text, nullable=False)
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)


class ProjectArchitectureDecisionModel(Base):
    __tablename__ = "project_architecture_decisions"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    decision_id: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    project_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="PROPOSED")
    payload: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)


class ProjectTemplateRegistryModel(Base):
    __tablename__ = "project_template_registry"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    template_id: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    current_version: Mapped[str] = mapped_column(String(32), nullable=False)
    supported_profiles: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)


class ProjectTemplateVersionModel(Base):
    __tablename__ = "project_template_versions"
    __table_args__ = (
        UniqueConstraint("template_id", "version", name="uq_project_template_version"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    template_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("project_template_registry.template_id", ondelete="CASCADE"),
        nullable=False, index=True,
    )
    version: Mapped[str] = mapped_column(String(32), nullable=False)
    payload: Mapped[str] = mapped_column(Text, nullable=False)
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)


class ProjectGenerationPlanModel(Base):
    __tablename__ = "project_generation_plans"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    generation_plan_id: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    project_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    blueprint_id: Mapped[str] = mapped_column(String(64), nullable=False)
    target_directory: Mapped[str] = mapped_column(Text, nullable=False)
    payload: Mapped[str] = mapped_column(Text, nullable=False)
    immutable: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)


class ProjectGenerationRunModel(Base):
    __tablename__ = "project_generation_runs"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    run_id: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    generation_plan_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("project_generation_plans.generation_plan_id", ondelete="CASCADE"),
        nullable=False, index=True,
    )
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="PENDING")
    payload: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)


class ProjectBaselineModel(Base):
    __tablename__ = "project_baselines"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    baseline_id: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    project_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    project_path: Mapped[str] = mapped_column(Text, nullable=False)
    project_fingerprint: Mapped[str] = mapped_column(String(64), nullable=False)
    payload: Mapped[str] = mapped_column(Text, nullable=False)
    immutable: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)


class ProjectGapMatrixModel(Base):
    __tablename__ = "project_gap_matrices"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    matrix_id: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    project_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    baseline_id: Mapped[str] = mapped_column(String(64), nullable=False)
    payload: Mapped[str] = mapped_column(Text, nullable=False)
    immutable: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)


class ProjectGapModel(Base):
    __tablename__ = "project_gaps"
    __table_args__ = (
        UniqueConstraint("project_id", "gap_id", name="uq_project_gap"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    gap_id: Mapped[str] = mapped_column(String(64), nullable=False)
    matrix_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("project_gap_matrices.matrix_id", ondelete="CASCADE"),
        nullable=False, index=True,
    )
    project_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    baseline_id: Mapped[str] = mapped_column(String(64), nullable=False)
    rule_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    rule_version: Mapped[str] = mapped_column(String(32), nullable=False, default="")
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="CONFIRMED")
    severity: Mapped[str] = mapped_column(String(16), nullable=False, default="LOW")
    payload: Mapped[str] = mapped_column(Text, nullable=False, default="{}")


class MigrationPlanModel(Base):
    __tablename__ = "migration_plans"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    migration_plan_id: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    project_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    baseline_id: Mapped[str] = mapped_column(String(64), nullable=False)
    current_version: Mapped[str] = mapped_column(String(32), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="DRAFT")
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)


class MigrationPlanVersionModel(Base):
    __tablename__ = "migration_plan_versions"
    __table_args__ = (
        UniqueConstraint("migration_plan_id", "version", name="uq_migration_plan_version"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    migration_plan_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("migration_plans.migration_plan_id", ondelete="CASCADE"),
        nullable=False, index=True,
    )
    version: Mapped[str] = mapped_column(String(32), nullable=False)
    payload: Mapped[str] = mapped_column(Text, nullable=False)
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)


class MigrationStageModel(Base):
    __tablename__ = "migration_stages"
    __table_args__ = (
        UniqueConstraint("migration_plan_id", "stage_id", name="uq_migration_stage"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    stage_id: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    migration_plan_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("migration_plans.migration_plan_id", ondelete="CASCADE"),
        nullable=False, index=True,
    )
    sequence: Mapped[int] = mapped_column(Integer, nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="PLANNED")
    payload: Mapped[str] = mapped_column(Text, nullable=False, default="{}")


class MigrationStageDependencyModel(Base):
    __tablename__ = "migration_stage_dependencies"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    migration_plan_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    stage_id: Mapped[str] = mapped_column(String(64), nullable=False)
    depends_on: Mapped[str] = mapped_column(String(64), nullable=False)


class MigrationStageApprovalModel(Base):
    __tablename__ = "migration_stage_approvals"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    approval_id: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    stage_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("migration_stages.stage_id", ondelete="CASCADE"),
        nullable=False, index=True,
    )
    plan_version: Mapped[str] = mapped_column(String(32), nullable=False)
    project_fingerprint: Mapped[str] = mapped_column(String(64), nullable=False)
    allowed_paths: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    decision: Mapped[str] = mapped_column(String(16), nullable=False, default="PENDING")
    reason: Mapped[str] = mapped_column(Text, nullable=False, default="")
    expires_at: Mapped[datetime] = mapped_column(DateTime)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)


class MigrationWorktreeModel(Base):
    __tablename__ = "migration_worktrees"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    worktree_id: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    migration_plan_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("migration_plans.migration_plan_id", ondelete="CASCADE"),
        nullable=False, index=True,
    )
    branch: Mapped[str] = mapped_column(String(128), nullable=False)
    path: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="ACTIVE")
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)


class MigrationChangeSetModel(Base):
    __tablename__ = "migration_change_sets"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    change_set_id: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    stage_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("migration_stages.stage_id", ondelete="CASCADE"),
        nullable=False, index=True,
    )
    project_fingerprint: Mapped[str] = mapped_column(String(64), nullable=False)
    payload: Mapped[str] = mapped_column(Text, nullable=False)
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    immutable: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)


class MigrationChangeModel(Base):
    __tablename__ = "migration_changes"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    change_set_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("migration_change_sets.change_set_id", ondelete="CASCADE"),
        nullable=False, index=True,
    )
    change_id: Mapped[str] = mapped_column(String(64), nullable=False)
    change_type: Mapped[str] = mapped_column(String(32), nullable=False)
    path: Mapped[str] = mapped_column(Text, nullable=False)
    before_hash: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    after_hash: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    rule_ids: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    gap_ids: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    generator: Mapped[str] = mapped_column(String(64), nullable=False, default="")


class MigrationExecutorRunModel(Base):
    __tablename__ = "migration_executor_runs"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    run_id: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    stage_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("migration_stages.stage_id", ondelete="CASCADE"),
        nullable=False, index=True,
    )
    executor_id: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    summary: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)


class MigrationTestPlanModel(Base):
    __tablename__ = "migration_test_plans"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    test_plan_id: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    stage_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("migration_stages.stage_id", ondelete="CASCADE"),
        nullable=False, index=True,
    )
    payload: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)


class MigrationTestRunModel(Base):
    __tablename__ = "migration_test_runs"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    test_run_id: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    test_plan_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("migration_test_plans.test_plan_id", ondelete="CASCADE"),
        nullable=False, index=True,
    )
    command: Mapped[str] = mapped_column(Text, nullable=False)
    exit_code: Mapped[int] = mapped_column(Integer, nullable=False)
    executed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    output_summary: Mapped[str] = mapped_column(Text, nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)


class MigrationGateResultModel(Base):
    __tablename__ = "migration_gate_results"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    stage_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("migration_stages.stage_id", ondelete="CASCADE"),
        nullable=False, index=True,
    )
    gate_id: Mapped[str] = mapped_column(String(64), nullable=False)
    result: Mapped[str] = mapped_column(String(32), nullable=False)
    detail: Mapped[str] = mapped_column(Text, nullable=False, default="")


class MigrationStageResultModel(Base):
    __tablename__ = "migration_stage_results"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    stage_result_id: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    stage_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("migration_stages.stage_id", ondelete="CASCADE"),
        nullable=False, index=True,
    )
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    payload: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    immutable: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)


class MigrationComparisonModel(Base):
    __tablename__ = "migration_comparisons"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    comparison_id: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    migration_plan_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("migration_plans.migration_plan_id", ondelete="CASCADE"),
        nullable=False, index=True,
    )
    payload: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)


class MigrationRollbackModel(Base):
    __tablename__ = "migration_rollbacks"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    rollback_id: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    stage_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("migration_stages.stage_id", ondelete="CASCADE"),
        nullable=False, index=True,
    )
    rollback_type: Mapped[str] = mapped_column(String(64), nullable=False)
    result: Mapped[str] = mapped_column(String(32), nullable=False)
    payload: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)


class MigrationCommitModel(Base):
    __tablename__ = "migration_commits"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    commit_id: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    stage_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("migration_stages.stage_id", ondelete="CASCADE"),
        nullable=False, index=True,
    )
    commit_sha: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    message: Mapped[str] = mapped_column(Text, nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)


class ProjectAcceptanceRunModel(Base):
    __tablename__ = "project_acceptance_runs"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    acceptance_id: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    project_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    acceptance_type: Mapped[str] = mapped_column(String(32), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="PENDING")
    payload: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    immutable: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)


class ProjectLockVersionModel(Base):
    __tablename__ = "project_lock_versions"
    __table_args__ = (
        UniqueConstraint("project_id", "version", name="uq_project_lock_version"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    project_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    version: Mapped[str] = mapped_column(String(32), nullable=False)
    payload: Mapped[str] = mapped_column(Text, nullable=False)
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)


class ExperienceCandidateModel(Base):
    __tablename__ = "experience_candidates"
    __table_args__ = (
        UniqueConstraint("project_id", "dedup_key", name="uq_experience_candidate"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    candidate_id: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    project_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="REVIEW_QUEUED")
    dedup_key: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    payload: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)


class MigrationDiagnosticModel(Base):
    __tablename__ = "project_migration_diagnostics"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    diagnostic_id: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    project_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    diagnostic_type: Mapped[str] = mapped_column(String(32), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False, default="")
    payload: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
