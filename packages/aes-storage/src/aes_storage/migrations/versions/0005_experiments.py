"""Create S5 experiment registry and harness tables.

Revision ID: 0005
Revises: 0004
Create Date: 2026-08-02
"""

from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0005"
down_revision: Union[str, Sequence[str], None] = "0004"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "experiment_candidates",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("experiment_id", sa.String(length=128), nullable=False, index=True),
        sa.Column(
            "compile_run_id",
            sa.String(length=64),
            sa.ForeignKey("compile_runs.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "source_snapshot_id",
            sa.String(length=255),
            sa.ForeignKey("source_snapshots.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("source_file", sa.Text(), nullable=False, server_default=""),
        sa.Column("title", sa.Text(), nullable=False),
        sa.Column("chapter", sa.Text(), nullable=False, server_default=""),
        sa.Column("experiment_number", sa.String(length=64)),
        sa.Column("declaration_block_ids", sa.Text(), nullable=False, server_default="[]"),
        sa.Column("purpose", sa.Text(), nullable=False, server_default=""),
        sa.Column("steps", sa.Text(), nullable=False, server_default="[]"),
        sa.Column("metrics", sa.Text(), nullable=False, server_default="[]"),
        sa.Column("gates", sa.Text(), nullable=False, server_default="[]"),
        sa.Column("environment_notes", sa.Text(), nullable=False, server_default="[]"),
        sa.Column("external_repository", sa.Text()),
        sa.Column("external_commit", sa.String(length=40)),
        sa.Column("missing_fields", sa.Text(), nullable=False, server_default="[]"),
        sa.Column("registry_status", sa.String(length=32), nullable=False, index=True),
        sa.Column("risk_level", sa.String(length=16), nullable=False, server_default="LOW"),
        sa.Column("upstream", sa.Text(), nullable=False, server_default="null"),
        sa.Column("dedup_key", sa.String(length=255), nullable=False, index=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_table(
        "experiments",
        sa.Column("id", sa.String(length=128), primary_key=True),
        sa.Column("title", sa.Text(), nullable=False),
        sa.Column("chapter", sa.Text(), nullable=False, server_default=""),
        sa.Column(
            "source_snapshot_id",
            sa.String(length=255),
            sa.ForeignKey("source_snapshots.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("source_path", sa.Text(), nullable=False, server_default=""),
        sa.Column(
            "experiment_type",
            sa.String(length=32),
            nullable=False,
            server_default="READING_ONLY",
        ),
        sa.Column("registry_status", sa.String(length=32), nullable=False, index=True),
        sa.Column(
            "preparation_status",
            sa.String(length=32),
            nullable=False,
            server_default="NOT_PREPARED",
        ),
        sa.Column("risk_level", sa.String(length=16), nullable=False, server_default="LOW"),
        sa.Column("upstream_declared_status", sa.String(length=64)),
        sa.Column("upstream_status_raw", sa.Text()),
        sa.Column("latest_result", sa.String(length=32)),
        sa.Column("content_hash", sa.String(length=64), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
    )
    op.create_table(
        "experiment_versions",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column(
            "experiment_id",
            sa.String(length=128),
            sa.ForeignKey("experiments.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("manifest", sa.Text(), nullable=False),
        sa.Column("manifest_hash", sa.String(length=64), nullable=False),
        sa.Column("supersedes_version", sa.Integer()),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.UniqueConstraint("experiment_id", "version", name="uq_experiment_version"),
    )
    op.create_table(
        "experiment_sources",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column(
            "experiment_id",
            sa.String(length=128),
            sa.ForeignKey("experiments.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column(
            "compile_run_id",
            sa.String(length=64),
            sa.ForeignKey("compile_runs.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "source_snapshot_id",
            sa.String(length=255),
            sa.ForeignKey("source_snapshots.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "source_block_id",
            sa.String(length=255),
            sa.ForeignKey("source_blocks.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("declaration_id", sa.String(length=128)),
        sa.Column("role", sa.String(length=32), nullable=False, server_default="PRIMARY"),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.UniqueConstraint(
            "experiment_id", "source_block_id", name="uq_experiment_source_block"
        ),
    )
    op.create_table(
        "experiment_dependencies",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column(
            "experiment_id",
            sa.String(length=128),
            sa.ForeignKey("experiments.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("manifest_version", sa.Integer(), nullable=False),
        sa.Column("dependency_name", sa.String(length=255), nullable=False),
        sa.Column("version_spec", sa.String(length=128)),
        sa.Column("kind", sa.String(length=32), nullable=False, server_default="python_package"),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.UniqueConstraint(
            "experiment_id",
            "manifest_version",
            "dependency_name",
            "kind",
            name="uq_experiment_dependency",
        ),
    )
    op.create_table(
        "experiment_external_repositories",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column(
            "experiment_id",
            sa.String(length=128),
            sa.ForeignKey("experiments.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column("manifest_version", sa.Integer(), nullable=False),
        sa.Column("repository_url", sa.Text(), nullable=False),
        sa.Column("commit_sha", sa.String(length=40)),
        sa.Column("license_id", sa.String(length=128)),
        sa.Column(
            "license_review_required",
            sa.Boolean(),
            nullable=False,
            server_default=sa.true(),
        ),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="REGISTERED"),
        sa.Column("risk", sa.String(length=16), nullable=False, server_default="LOW"),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.UniqueConstraint(
            "experiment_id",
            "manifest_version",
            "repository_url",
            name="uq_experiment_external_repo",
        ),
    )
    op.create_table(
        "experiment_reviews",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column(
            "experiment_id",
            sa.String(length=128),
            sa.ForeignKey("experiments.id", ondelete="SET NULL"),
            index=True,
        ),
        sa.Column(
            "candidate_id",
            sa.String(length=64),
            sa.ForeignKey("experiment_candidates.id", ondelete="SET NULL"),
        ),
        sa.Column("decision", sa.String(length=32), nullable=False),
        sa.Column("reviewer_type", sa.String(length=32), nullable=False, server_default="HUMAN"),
        sa.Column("reviewer_id", sa.String(length=128), nullable=False),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("rule_id", sa.String(length=128)),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_table(
        "experiment_approvals",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column(
            "experiment_id",
            sa.String(length=128),
            sa.ForeignKey("experiments.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column("manifest_version", sa.Integer(), nullable=False),
        sa.Column("operation", sa.String(length=64), nullable=False),
        sa.Column("scope", sa.Text(), nullable=False, server_default=""),
        sa.Column("decision", sa.String(length=32), nullable=False, server_default="PENDING"),
        sa.Column("reason", sa.Text(), nullable=False, server_default=""),
        sa.Column("approver", sa.String(length=128), nullable=False, server_default="human"),
        sa.Column("requested_at", sa.DateTime(), nullable=False),
        sa.Column("approved_at", sa.DateTime()),
        sa.Column("expires_at", sa.DateTime()),
    )
    op.create_table(
        "experiment_environments",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("environment_id", sa.String(length=128), nullable=False, index=True),
        sa.Column("fingerprint", sa.Text(), nullable=False),
        sa.Column("fingerprint_hash", sa.String(length=64), nullable=False, index=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_table(
        "experiment_runs",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column(
            "experiment_id",
            sa.String(length=128),
            sa.ForeignKey("experiments.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column("manifest_version", sa.Integer(), nullable=False),
        sa.Column(
            "source_snapshot_id",
            sa.String(length=255),
            sa.ForeignKey("source_snapshots.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("source_commit", sa.String(length=40)),
        sa.Column("runner_id", sa.String(length=128), nullable=False),
        sa.Column("runner_version", sa.String(length=32), nullable=False),
        sa.Column("harness_version", sa.String(length=32), nullable=False),
        sa.Column("workspace_id", sa.String(length=128), nullable=False),
        sa.Column("approval_ids", sa.Text(), nullable=False, server_default="[]"),
        sa.Column(
            "environment_id",
            sa.String(length=64),
            sa.ForeignKey("experiment_environments.id", ondelete="SET NULL"),
        ),
        sa.Column("status", sa.String(length=32), nullable=False, index=True),
        sa.Column("started_at", sa.DateTime()),
        sa.Column("completed_at", sa.DateTime()),
        sa.Column("exit_code", sa.Integer()),
        sa.Column("termination_reason", sa.String(length=64)),
        sa.Column("resource_usage", sa.Text(), nullable=False, server_default="{}"),
        sa.Column("error", sa.Text()),
        sa.Column("stdout_artifact", sa.String(length=128)),
        sa.Column("stderr_artifact", sa.String(length=128)),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_table(
        "experiment_results",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column(
            "run_id",
            sa.String(length=64),
            sa.ForeignKey("experiment_runs.id", ondelete="CASCADE"),
            nullable=False,
            unique=True,
        ),
        sa.Column(
            "experiment_id",
            sa.String(length=128),
            sa.ForeignKey("experiments.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column("status", sa.String(length=32), nullable=False, index=True),
        sa.Column(
            "environment_id",
            sa.String(length=64),
            sa.ForeignKey("experiment_environments.id", ondelete="SET NULL"),
        ),
        sa.Column("runner_version", sa.String(length=32), nullable=False),
        sa.Column("started_at", sa.DateTime(), nullable=False),
        sa.Column("finished_at", sa.DateTime(), nullable=False),
        sa.Column("exit_code", sa.Integer()),
        sa.Column("summary", sa.Text(), nullable=False, server_default=""),
        sa.Column(
            "supersedes_result_id",
            sa.String(length=64),
            sa.ForeignKey("experiment_results.id", ondelete="SET NULL"),
        ),
        sa.Column("review_status", sa.String(length=32), nullable=False, server_default="NONE"),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_table(
        "experiment_metrics",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column(
            "run_id",
            sa.String(length=64),
            sa.ForeignKey("experiment_runs.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column(
            "result_id",
            sa.String(length=64),
            sa.ForeignKey("experiment_results.id", ondelete="CASCADE"),
        ),
        sa.Column("metric_id", sa.String(length=128), nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("value", sa.Text(), nullable=False),
        sa.Column("unit", sa.String(length=64)),
        sa.Column("aggregation", sa.String(length=32), nullable=False, server_default="scalar"),
        sa.Column("source", sa.String(length=64), nullable=False, server_default="runner"),
        sa.Column("collector", sa.String(length=64), nullable=False, server_default="process"),
        sa.Column("validity", sa.String(length=32), nullable=False, server_default="valid"),
        sa.UniqueConstraint("run_id", "metric_id", name="uq_experiment_metric"),
    )
    op.create_table(
        "experiment_gates",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column(
            "experiment_id",
            sa.String(length=128),
            sa.ForeignKey("experiments.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("manifest_version", sa.Integer(), nullable=False),
        sa.Column("gate_id", sa.String(length=128), nullable=False),
        sa.Column("gate_type", sa.String(length=32), nullable=False),
        sa.Column("description", sa.Text(), nullable=False, server_default=""),
        sa.Column("metric_id", sa.String(length=128)),
        sa.Column("expected", sa.Text(), nullable=False, server_default="null"),
        sa.Column("operator", sa.String(length=8)),
        sa.Column("min_value", sa.Float()),
        sa.Column("max_value", sa.Float()),
        sa.Column("allowed_values", sa.Text(), nullable=False, server_default="[]"),
        sa.Column("blocking", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("check", sa.Text(), nullable=False, server_default=""),
        sa.Column("custom_check_id", sa.String(length=128)),
        sa.UniqueConstraint(
            "experiment_id",
            "manifest_version",
            "gate_id",
            name="uq_experiment_gate_def",
        ),
    )
    op.create_table(
        "experiment_gate_results",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column(
            "run_id",
            sa.String(length=64),
            sa.ForeignKey("experiment_runs.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column(
            "result_id",
            sa.String(length=64),
            sa.ForeignKey("experiment_results.id", ondelete="CASCADE"),
        ),
        sa.Column("gate_id", sa.String(length=128), nullable=False),
        sa.Column("metric_id", sa.String(length=128)),
        sa.Column("operator", sa.String(length=8)),
        sa.Column("expected", sa.Text(), nullable=False, server_default="null"),
        sa.Column("actual", sa.Text(), nullable=False, server_default="null"),
        sa.Column("passed", sa.Boolean(), nullable=False),
        sa.Column("blocking", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("reason", sa.Text(), nullable=False, server_default=""),
        sa.UniqueConstraint("run_id", "gate_id", name="uq_experiment_gate_result"),
    )
    op.create_table(
        "experiment_artifacts",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column(
            "run_id",
            sa.String(length=64),
            sa.ForeignKey("experiment_runs.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column(
            "result_id",
            sa.String(length=64),
            sa.ForeignKey("experiment_results.id", ondelete="CASCADE"),
        ),
        sa.Column("artifact_id", sa.String(length=128), nullable=False),
        sa.Column("artifact_type", sa.String(length=32), nullable=False),
        sa.Column("filename", sa.Text(), nullable=False),
        sa.Column(
            "mime",
            sa.String(length=128),
            nullable=False,
            server_default="application/octet-stream",
        ),
        sa.Column("size", sa.Integer(), nullable=False),
        sa.Column("sha256", sa.String(length=64), nullable=False),
        sa.Column("generated_at", sa.DateTime(), nullable=False),
        sa.Column("producer", sa.String(length=128), nullable=False, server_default="harness"),
        sa.Column("sensitive", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("retention", sa.String(length=32), nullable=False, server_default="stage"),
        sa.Column("local_path", sa.Text(), nullable=False, server_default=""),
        sa.Column("complete", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.UniqueConstraint("run_id", "artifact_id", name="uq_experiment_artifact"),
    )
    op.create_table(
        "experiment_diagnostics",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column(
            "run_id",
            sa.String(length=64),
            sa.ForeignKey("experiment_runs.id", ondelete="CASCADE"),
            index=True,
        ),
        sa.Column(
            "experiment_id",
            sa.String(length=128),
            sa.ForeignKey("experiments.id", ondelete="CASCADE"),
            index=True,
        ),
        sa.Column("level", sa.String(length=32), nullable=False),
        sa.Column("code", sa.String(length=64), nullable=False),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column("meta", sa.Text(), nullable=False, server_default="{}"),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_table(
        "runner_registry",
        sa.Column("runner_id", sa.String(length=128), primary_key=True),
        sa.Column("runner_version", sa.String(length=32), nullable=False),
        sa.Column("description", sa.Text(), nullable=False, server_default=""),
        sa.Column("enabled", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("execution_modes", sa.Text(), nullable=False, server_default="[]"),
        sa.Column("risk_levels", sa.Text(), nullable=False, server_default="[]"),
        sa.Column("config", sa.Text(), nullable=False, server_default="{}"),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("runner_registry")
    op.drop_table("experiment_diagnostics")
    op.drop_table("experiment_artifacts")
    op.drop_table("experiment_gate_results")
    op.drop_table("experiment_gates")
    op.drop_table("experiment_metrics")
    op.drop_table("experiment_results")
    op.drop_table("experiment_runs")
    op.drop_table("experiment_environments")
    op.drop_table("experiment_approvals")
    op.drop_table("experiment_reviews")
    op.drop_table("experiment_external_repositories")
    op.drop_table("experiment_dependencies")
    op.drop_table("experiment_sources")
    op.drop_table("experiment_versions")
    op.drop_table("experiments")
    op.drop_table("experiment_candidates")
