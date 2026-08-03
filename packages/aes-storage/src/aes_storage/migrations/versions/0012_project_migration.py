"""Create S12 project creation and migration tables.

Revision ID: 0012
Revises: 0011
Create Date: 2026-08-03
"""

from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0012"
down_revision: Union[str, Sequence[str], None] = "0011"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "project_intents",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("intent_id", sa.String(length=64), nullable=False, unique=True),
        sa.Column("project_id", sa.String(length=64), nullable=False, index=True),
        sa.Column("current_version", sa.String(length=32), nullable=False),
        sa.Column("project_type", sa.String(length=32), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="DRAFT"),
        sa.Column("content_hash", sa.String(length=64), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
    )
    op.create_table(
        "project_intent_versions",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column(
            "intent_id",
            sa.String(length=64),
            sa.ForeignKey("project_intents.intent_id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column("version", sa.String(length=32), nullable=False),
        sa.Column("payload", sa.Text(), nullable=False),
        sa.Column("content_hash", sa.String(length=64), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.UniqueConstraint("intent_id", "version", name="uq_project_intent_version"),
    )
    op.create_table(
        "project_blueprints",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("blueprint_id", sa.String(length=64), nullable=False, unique=True),
        sa.Column("project_id", sa.String(length=64), nullable=False, index=True),
        sa.Column("intent_id", sa.String(length=64), nullable=False),
        sa.Column("current_version", sa.String(length=32), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="DRAFT"),
        sa.Column("content_hash", sa.String(length=64), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
    )
    op.create_table(
        "project_blueprint_versions",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column(
            "blueprint_id",
            sa.String(length=64),
            sa.ForeignKey("project_blueprints.blueprint_id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column("version", sa.String(length=32), nullable=False),
        sa.Column("payload", sa.Text(), nullable=False),
        sa.Column("content_hash", sa.String(length=64), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.UniqueConstraint("blueprint_id", "version", name="uq_project_blueprint_version"),
    )
    op.create_table(
        "project_architecture_decisions",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("decision_id", sa.String(length=64), nullable=False, unique=True),
        sa.Column("project_id", sa.String(length=64), nullable=False, index=True),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="PROPOSED"),
        sa.Column("payload", sa.Text(), nullable=False, server_default="{}"),
        sa.Column("content_hash", sa.String(length=64), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_table(
        "project_template_registry",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("template_id", sa.String(length=64), nullable=False, unique=True),
        sa.Column("current_version", sa.String(length=32), nullable=False),
        sa.Column("supported_profiles", sa.Text(), nullable=False, server_default="[]"),
        sa.Column("content_hash", sa.String(length=64), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_table(
        "project_template_versions",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column(
            "template_id",
            sa.String(length=64),
            sa.ForeignKey("project_template_registry.template_id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column("version", sa.String(length=32), nullable=False),
        sa.Column("payload", sa.Text(), nullable=False),
        sa.Column("content_hash", sa.String(length=64), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.UniqueConstraint("template_id", "version", name="uq_project_template_version"),
    )
    op.create_table(
        "project_generation_plans",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("generation_plan_id", sa.String(length=64), nullable=False, unique=True),
        sa.Column("project_id", sa.String(length=64), nullable=False, index=True),
        sa.Column("blueprint_id", sa.String(length=64), nullable=False),
        sa.Column("target_directory", sa.Text(), nullable=False),
        sa.Column("payload", sa.Text(), nullable=False),
        sa.Column("immutable", sa.Boolean(), nullable=False, server_default="1"),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_table(
        "project_generation_runs",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("run_id", sa.String(length=64), nullable=False, unique=True),
        sa.Column(
            "generation_plan_id",
            sa.String(length=64),
            sa.ForeignKey("project_generation_plans.generation_plan_id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column("status", sa.String(length=16), nullable=False, server_default="PENDING"),
        sa.Column("payload", sa.Text(), nullable=False, server_default="{}"),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_table(
        "project_baselines",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("baseline_id", sa.String(length=64), nullable=False, unique=True),
        sa.Column("project_id", sa.String(length=64), nullable=False, index=True),
        sa.Column("project_path", sa.Text(), nullable=False),
        sa.Column("project_fingerprint", sa.String(length=64), nullable=False),
        sa.Column("payload", sa.Text(), nullable=False),
        sa.Column("immutable", sa.Boolean(), nullable=False, server_default="1"),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_table(
        "project_gap_matrices",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("matrix_id", sa.String(length=64), nullable=False, unique=True),
        sa.Column("project_id", sa.String(length=64), nullable=False, index=True),
        sa.Column("baseline_id", sa.String(length=64), nullable=False),
        sa.Column("payload", sa.Text(), nullable=False),
        sa.Column("immutable", sa.Boolean(), nullable=False, server_default="1"),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_table(
        "project_gaps",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("gap_id", sa.String(length=64), nullable=False),
        sa.Column(
            "matrix_id",
            sa.String(length=64),
            sa.ForeignKey("project_gap_matrices.matrix_id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column(
            "project_id",
            sa.String(length=64),
            index=True,
        ),
        sa.Column("baseline_id", sa.String(length=64), nullable=False),
        sa.Column("rule_id", sa.String(length=64), nullable=False, index=True),
        sa.Column("rule_version", sa.String(length=32), nullable=False, server_default=""),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="CONFIRMED"),
        sa.Column("severity", sa.String(length=16), nullable=False, server_default="LOW"),
        sa.Column("payload", sa.Text(), nullable=False, server_default="{}"),
        sa.UniqueConstraint("project_id", "gap_id", name="uq_project_gap"),
    )
    op.create_table(
        "migration_plans",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("migration_plan_id", sa.String(length=64), nullable=False, unique=True),
        sa.Column("project_id", sa.String(length=64), nullable=False, index=True),
        sa.Column("baseline_id", sa.String(length=64), nullable=False),
        sa.Column("current_version", sa.String(length=32), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="DRAFT"),
        sa.Column("content_hash", sa.String(length=64), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
    )
    op.create_table(
        "migration_plan_versions",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column(
            "migration_plan_id",
            sa.String(length=64),
            sa.ForeignKey("migration_plans.migration_plan_id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column("version", sa.String(length=32), nullable=False),
        sa.Column("payload", sa.Text(), nullable=False),
        sa.Column("content_hash", sa.String(length=64), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.UniqueConstraint("migration_plan_id", "version", name="uq_migration_plan_version"),
    )
    op.create_table(
        "migration_stages",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("stage_id", sa.String(length=64), nullable=False, unique=True),
        sa.Column(
            "migration_plan_id",
            sa.String(length=64),
            sa.ForeignKey("migration_plans.migration_plan_id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column("sequence", sa.Integer(), nullable=False),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="PLANNED"),
        sa.Column("payload", sa.Text(), nullable=False, server_default="{}"),
        sa.UniqueConstraint("migration_plan_id", "stage_id", name="uq_migration_stage"),
    )
    op.create_table(
        "migration_stage_dependencies",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("migration_plan_id", sa.String(length=64), nullable=False, index=True),
        sa.Column("stage_id", sa.String(length=64), nullable=False),
        sa.Column("depends_on", sa.String(length=64), nullable=False),
    )
    op.create_table(
        "migration_stage_approvals",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("approval_id", sa.String(length=64), nullable=False, unique=True),
        sa.Column(
            "stage_id",
            sa.String(length=64),
            sa.ForeignKey("migration_stages.stage_id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column("plan_version", sa.String(length=32), nullable=False),
        sa.Column("project_fingerprint", sa.String(length=64), nullable=False),
        sa.Column("allowed_paths", sa.Text(), nullable=False, server_default="[]"),
        sa.Column("decision", sa.String(length=16), nullable=False, server_default="PENDING"),
        sa.Column("reason", sa.Text(), nullable=False, server_default=""),
        sa.Column("expires_at", sa.DateTime()),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_table(
        "migration_worktrees",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("worktree_id", sa.String(length=64), nullable=False, unique=True),
        sa.Column(
            "migration_plan_id",
            sa.String(length=64),
            sa.ForeignKey("migration_plans.migration_plan_id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column("branch", sa.String(length=128), nullable=False),
        sa.Column("path", sa.Text(), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="ACTIVE"),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_table(
        "migration_change_sets",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("change_set_id", sa.String(length=64), nullable=False, unique=True),
        sa.Column(
            "stage_id",
            sa.String(length=64),
            sa.ForeignKey("migration_stages.stage_id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column("project_fingerprint", sa.String(length=64), nullable=False),
        sa.Column("payload", sa.Text(), nullable=False),
        sa.Column("content_hash", sa.String(length=64), nullable=False),
        sa.Column("immutable", sa.Boolean(), nullable=False, server_default="1"),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_table(
        "migration_changes",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column(
            "change_set_id",
            sa.String(length=64),
            sa.ForeignKey("migration_change_sets.change_set_id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column("change_id", sa.String(length=64), nullable=False),
        sa.Column("change_type", sa.String(length=32), nullable=False),
        sa.Column("path", sa.Text(), nullable=False),
        sa.Column("before_hash", sa.String(length=64), nullable=False, server_default=""),
        sa.Column("after_hash", sa.String(length=64), nullable=False, server_default=""),
        sa.Column("rule_ids", sa.Text(), nullable=False, server_default="[]"),
        sa.Column("gap_ids", sa.Text(), nullable=False, server_default="[]"),
        sa.Column("generator", sa.String(length=64), nullable=False, server_default=""),
    )
    op.create_table(
        "migration_executor_runs",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("run_id", sa.String(length=64), nullable=False, unique=True),
        sa.Column(
            "stage_id",
            sa.String(length=64),
            sa.ForeignKey("migration_stages.stage_id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column("executor_id", sa.String(length=64), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("summary", sa.Text(), nullable=False, server_default="{}"),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_table(
        "migration_test_plans",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("test_plan_id", sa.String(length=64), nullable=False, unique=True),
        sa.Column(
            "stage_id",
            sa.String(length=64),
            sa.ForeignKey("migration_stages.stage_id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column("payload", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_table(
        "migration_test_runs",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("test_run_id", sa.String(length=64), nullable=False, unique=True),
        sa.Column(
            "test_plan_id",
            sa.String(length=64),
            sa.ForeignKey("migration_test_plans.test_plan_id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column("command", sa.Text(), nullable=False),
        sa.Column("exit_code", sa.Integer(), nullable=False),
        sa.Column("executed", sa.Boolean(), nullable=False, server_default="0"),
        sa.Column("output_summary", sa.Text(), nullable=False, server_default=""),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_table(
        "migration_gate_results",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column(
            "stage_id",
            sa.String(length=64),
            sa.ForeignKey("migration_stages.stage_id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column("gate_id", sa.String(length=64), nullable=False),
        sa.Column("result", sa.String(length=32), nullable=False),
        sa.Column("detail", sa.Text(), nullable=False, server_default=""),
    )
    op.create_table(
        "migration_stage_results",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("stage_result_id", sa.String(length=64), nullable=False, unique=True),
        sa.Column(
            "stage_id",
            sa.String(length=64),
            sa.ForeignKey("migration_stages.stage_id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("payload", sa.Text(), nullable=False, server_default="{}"),
        sa.Column("immutable", sa.Boolean(), nullable=False, server_default="1"),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_table(
        "migration_comparisons",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("comparison_id", sa.String(length=64), nullable=False, unique=True),
        sa.Column(
            "migration_plan_id",
            sa.String(length=64),
            sa.ForeignKey("migration_plans.migration_plan_id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column("payload", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_table(
        "migration_rollbacks",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("rollback_id", sa.String(length=64), nullable=False, unique=True),
        sa.Column(
            "stage_id",
            sa.String(length=64),
            sa.ForeignKey("migration_stages.stage_id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column("rollback_type", sa.String(length=64), nullable=False),
        sa.Column("result", sa.String(length=32), nullable=False),
        sa.Column("payload", sa.Text(), nullable=False, server_default="{}"),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_table(
        "migration_commits",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("commit_id", sa.String(length=64), nullable=False, unique=True),
        sa.Column(
            "stage_id",
            sa.String(length=64),
            sa.ForeignKey("migration_stages.stage_id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column("commit_sha", sa.String(length=64), nullable=False, server_default=""),
        sa.Column("message", sa.Text(), nullable=False, server_default=""),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_table(
        "project_acceptance_runs",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("acceptance_id", sa.String(length=64), nullable=False, unique=True),
        sa.Column("project_id", sa.String(length=64), nullable=False, index=True),
        sa.Column("acceptance_type", sa.String(length=32), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="PENDING"),
        sa.Column("payload", sa.Text(), nullable=False, server_default="{}"),
        sa.Column("immutable", sa.Boolean(), nullable=False, server_default="1"),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_table(
        "project_lock_versions",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("project_id", sa.String(length=64), nullable=False, index=True),
        sa.Column("version", sa.String(length=32), nullable=False),
        sa.Column("payload", sa.Text(), nullable=False),
        sa.Column("content_hash", sa.String(length=64), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.UniqueConstraint("project_id", "version", name="uq_project_lock_version"),
    )
    op.create_table(
        "experience_candidates",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("candidate_id", sa.String(length=64), nullable=False, unique=True),
        sa.Column("project_id", sa.String(length=64), nullable=False, index=True),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="REVIEW_QUEUED"),
        sa.Column("dedup_key", sa.String(length=64), nullable=False, server_default=""),
        sa.Column("payload", sa.Text(), nullable=False, server_default="{}"),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.UniqueConstraint("project_id", "dedup_key", name="uq_experience_candidate"),
    )
    op.create_table(
        "project_migration_diagnostics",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("diagnostic_id", sa.String(length=64), nullable=False, unique=True),
        sa.Column("project_id", sa.String(length=64), nullable=False, index=True),
        sa.Column("diagnostic_type", sa.String(length=32), nullable=False),
        sa.Column("message", sa.Text(), nullable=False, server_default=""),
        sa.Column("payload", sa.Text(), nullable=False, server_default="{}"),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )


def downgrade() -> None:
    for table in reversed(
        [
            "project_migration_diagnostics",
            "experience_candidates",
            "project_lock_versions",
            "project_acceptance_runs",
            "migration_commits",
            "migration_rollbacks",
            "migration_comparisons",
            "migration_stage_results",
            "migration_gate_results",
            "migration_test_runs",
            "migration_test_plans",
            "migration_executor_runs",
            "migration_changes",
            "migration_change_sets",
            "migration_worktrees",
            "migration_stage_approvals",
            "migration_stage_dependencies",
            "migration_stages",
            "migration_plan_versions",
            "migration_plans",
            "project_gaps",
            "project_gap_matrices",
            "project_baselines",
            "project_generation_runs",
            "project_generation_plans",
            "project_template_versions",
            "project_template_registry",
            "project_architecture_decisions",
            "project_blueprint_versions",
            "project_blueprints",
            "project_intent_versions",
            "project_intents",
        ]
    ):
        op.drop_table(table)
