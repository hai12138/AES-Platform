"""Create S13 E3 tables: generic agent host / provider / execution / task domain.

Revision ID: 0015
Revises: 0014
Create Date: 2026-08-04

Brand-neutral: no table/column names reference a specific host or provider.
"""

from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0015"
down_revision: Union[str, Sequence[str], None] = "0014"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # --- registries --------------------------------------------------------
    op.create_table(
        "agent_hosts",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("host_type", sa.String(length=64), nullable=False, unique=True),
        sa.Column("adapter_version", sa.String(length=32), nullable=False, server_default=""),
        sa.Column("display_name", sa.String(length=128), nullable=False, server_default=""),
        sa.Column("enabled", sa.Boolean(), nullable=False, server_default="1"),
        sa.Column("payload", sa.Text(), nullable=False, server_default="{}"),
    )
    op.create_table(
        "agent_host_configurations",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("host_type", sa.String(length=64), nullable=False, index=True),
        sa.Column("configuration_ref", sa.Text(), nullable=False, server_default=""),
        sa.Column("status", sa.String(length=16), nullable=False, server_default="UNCONFIGURED"),
        sa.Column("capabilities_snapshot", sa.Text(), nullable=False, server_default="{}"),
        sa.Column("payload", sa.Text(), nullable=False, server_default="{}"),
    )
    op.create_table(
        "model_providers",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("provider_type", sa.String(length=64), nullable=False, unique=True),
        sa.Column("adapter_version", sa.String(length=32), nullable=False, server_default=""),
        sa.Column("display_name", sa.String(length=128), nullable=False, server_default=""),
        sa.Column("enabled", sa.Boolean(), nullable=False, server_default="1"),
        sa.Column("payload", sa.Text(), nullable=False, server_default="{}"),
    )
    op.create_table(
        "model_provider_configurations",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("provider_type", sa.String(length=64), nullable=False, index=True),
        sa.Column("profile_id", sa.String(length=64), nullable=False, server_default=""),
        sa.Column("base_url", sa.Text(), nullable=False, server_default=""),
        sa.Column("model", sa.String(length=128), nullable=False, server_default=""),
        # Secret reference only (e.g. env:MIMO_API_KEY); never a literal key.
        sa.Column("secret_ref", sa.String(length=128), nullable=False, server_default=""),
        sa.Column("request_timeout", sa.Integer(), nullable=False, server_default="30"),
        sa.Column("status", sa.String(length=16), nullable=False, server_default="UNCONFIGURED"),
        sa.Column("payload", sa.Text(), nullable=False, server_default="{}"),
    )
    op.create_table(
        "provider_profiles",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("profile_id", sa.String(length=64), nullable=False, unique=True),
        sa.Column("adapter_type", sa.String(length=64), nullable=False),
        sa.Column("display_name", sa.String(length=128), nullable=False, server_default=""),
        sa.Column("default_base_url", sa.Text(), nullable=False, server_default=""),
        sa.Column("supported_models", sa.Text(), nullable=False, server_default="[]"),
        sa.Column("payload", sa.Text(), nullable=False, server_default="{}"),
    )
    op.create_table(
        "execution_profiles",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("profile_id", sa.String(length=64), nullable=False, unique=True),
        sa.Column("name", sa.String(length=128), nullable=False),
        sa.Column("host_type", sa.String(length=64), nullable=False),
        sa.Column("provider_type", sa.String(length=64), nullable=False, server_default=""),
        sa.Column("provider_profile", sa.String(length=64), nullable=False, server_default=""),
        sa.Column("model", sa.String(length=128), nullable=False, server_default=""),
        sa.Column("provider_control_mode", sa.String(length=16), nullable=False, server_default="HOST_MANAGED"),
        sa.Column("max_model_requests", sa.Integer(), nullable=False, server_default="20"),
        sa.Column("allow_paid_overage", sa.Boolean(), nullable=False, server_default="0"),
        sa.Column("policy", sa.Text(), nullable=False, server_default="{}"),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )

    # --- tasks / plans / runs / events / artifacts ------------------------
    op.create_table(
        "tasks",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("task_id", sa.String(length=64), nullable=False, unique=True),
        sa.Column("project_id", sa.String(length=64), nullable=False, index=True),
        sa.Column("title", sa.String(length=255), nullable=False, server_default=""),
        sa.Column("goal", sa.Text(), nullable=False, server_default=""),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="DRAFT"),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
    )
    op.create_table(
        "task_plans",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("plan_id", sa.String(length=64), nullable=False, unique=True),
        sa.Column(
            "task_id", sa.String(length=64), sa.ForeignKey("tasks.task_id", ondelete="CASCADE"),
            nullable=False, index=True,
        ),
        sa.Column("goal", sa.Text(), nullable=False, server_default=""),
        sa.Column("assumptions", sa.Text(), nullable=False, server_default="[]"),
        sa.Column("steps", sa.Text(), nullable=False, server_default="[]"),
        sa.Column("files_allowed", sa.Text(), nullable=False, server_default="[]"),
        sa.Column("files_forbidden", sa.Text(), nullable=False, server_default="[]"),
        sa.Column("test_command", sa.Text(), nullable=False, server_default=""),
        sa.Column("risk_level", sa.String(length=16), nullable=False, server_default="MEDIUM"),
        sa.Column("estimated_model_requests", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("rollback_strategy", sa.Text(), nullable=False, server_default=""),
        sa.Column("policy", sa.Text(), nullable=False, server_default="{}"),
        sa.Column("status", sa.String(length=16), nullable=False, server_default="DRAFT"),
        sa.Column("approved_at", sa.DateTime(), nullable=True),
        sa.Column("approved_by", sa.String(length=64), nullable=False, server_default=""),
    )
    op.create_table(
        "task_runs",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("run_id", sa.String(length=64), nullable=False, unique=True),
        sa.Column(
            "task_id", sa.String(length=64), sa.ForeignKey("tasks.task_id", ondelete="CASCADE"),
            nullable=False, index=True,
        ),
        sa.Column(
            "plan_id", sa.String(length=64), sa.ForeignKey("task_plans.plan_id", ondelete="CASCADE"),
            nullable=False, index=True,
        ),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="PLANNED"),
        sa.Column("project_path", sa.Text(), nullable=False, server_default=""),
        sa.Column("baseline_commit", sa.String(length=64), nullable=False, server_default=""),
        sa.Column("baseline_hashes", sa.Text(), nullable=False, server_default="{}"),
        sa.Column("host_type", sa.String(length=64), nullable=False, server_default=""),
        sa.Column("provider_type", sa.String(length=64), nullable=False, server_default=""),
        sa.Column("provider_profile", sa.String(length=64), nullable=False, server_default=""),
        sa.Column("provider_control_mode", sa.String(length=16), nullable=False, server_default="HOST_MANAGED"),
        sa.Column("requested_model", sa.String(length=128), nullable=False, server_default=""),
        sa.Column("reported_model", sa.String(length=128), nullable=False, server_default=""),
        sa.Column("model_request_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("policy_violation", sa.Text(), nullable=False, server_default="{}"),
        sa.Column("diff_summary", sa.Text(), nullable=False, server_default="{}"),
        sa.Column("started_at", sa.DateTime(), nullable=True),
        sa.Column("completed_at", sa.DateTime(), nullable=True),
        sa.Column("payload", sa.Text(), nullable=False, server_default="{}"),
    )
    op.create_table(
        "task_events",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column(
            "run_id", sa.String(length=64), sa.ForeignKey("task_runs.run_id", ondelete="CASCADE"),
            nullable=False, index=True,
        ),
        sa.Column("sequence", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("event_type", sa.String(length=64), nullable=False),
        sa.Column("category", sa.String(length=32), nullable=False, server_default="SYSTEM"),
        sa.Column("phase", sa.String(length=32), nullable=False, server_default=""),
        sa.Column("status", sa.String(length=16), nullable=False, server_default=""),
        sa.Column("message", sa.Text(), nullable=False, server_default=""),
        sa.Column("source", sa.String(length=32), nullable=False, server_default="aes"),
        sa.Column("raw_reference", sa.String(length=255), nullable=False, server_default=""),
        sa.Column("event_metadata", sa.Text(), nullable=False, server_default="{}"),
        sa.Column("timestamp", sa.DateTime(), nullable=False),
    )
    op.create_table(
        "task_artifacts",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column(
            "run_id", sa.String(length=64), sa.ForeignKey("task_runs.run_id", ondelete="CASCADE"),
            nullable=False, index=True,
        ),
        sa.Column("artifact_type", sa.String(length=16), nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False, server_default=""),
        sa.Column("content", sa.Text(), nullable=False, server_default=""),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_table(
        "task_test_results",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column(
            "run_id", sa.String(length=64), sa.ForeignKey("task_runs.run_id", ondelete="CASCADE"),
            nullable=False, index=True,
        ),
        sa.Column("command", sa.Text(), nullable=False, server_default=""),
        sa.Column("exit_code", sa.Integer(), nullable=True),
        sa.Column("passed", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("failed", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("skipped", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("stdout", sa.Text(), nullable=False, server_default=""),
        sa.Column("stderr", sa.Text(), nullable=False, server_default=""),
        sa.Column("started_at", sa.DateTime(), nullable=False),
        sa.Column("completed_at", sa.DateTime(), nullable=True),
    )
    op.create_table(
        "task_reviews",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column(
            "run_id", sa.String(length=64), sa.ForeignKey("task_runs.run_id", ondelete="CASCADE"),
            nullable=False, unique=True, index=True,
        ),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("checks", sa.Text(), nullable=False, server_default="[]"),
        sa.Column("detail", sa.Text(), nullable=False, server_default=""),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_table(
        "task_decisions",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column(
            "run_id", sa.String(length=64), sa.ForeignKey("task_runs.run_id", ondelete="CASCADE"),
            nullable=False, index=True,
        ),
        sa.Column("decision", sa.String(length=16), nullable=False),
        sa.Column("note", sa.Text(), nullable=False, server_default=""),
        sa.Column("decided_at", sa.DateTime(), nullable=False),
    )


def downgrade() -> None:
    for table in reversed(
        [
            "task_decisions",
            "task_reviews",
            "task_test_results",
            "task_artifacts",
            "task_events",
            "task_runs",
            "task_plans",
            "tasks",
            "execution_profiles",
            "provider_profiles",
            "model_provider_configurations",
            "model_providers",
            "agent_host_configurations",
            "agent_hosts",
        ]
    ):
        op.drop_table(table)
