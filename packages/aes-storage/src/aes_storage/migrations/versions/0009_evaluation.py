"""Create S9 runtime evaluation and semantic review tables.

Revision ID: 0009
Revises: 0008
Create Date: 2026-08-02
"""

from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0009"
down_revision: Union[str, Sequence[str], None] = "0008"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "evaluation_datasets",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("dataset_id", sa.String(length=64), nullable=False, unique=True),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("current_version", sa.String(length=32), nullable=False),
        sa.Column("description", sa.Text(), nullable=False, server_default=""),
        sa.Column("content_hash", sa.String(length=64), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_table(
        "evaluation_dataset_versions",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column(
            "dataset_id",
            sa.String(length=64),
            sa.ForeignKey("evaluation_datasets.dataset_id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column("version", sa.String(length=32), nullable=False),
        sa.Column("payload", sa.Text(), nullable=False),
        sa.Column("content_hash", sa.String(length=64), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.UniqueConstraint("dataset_id", "version", name="uq_eval_dataset_version"),
    )
    op.create_table(
        "evaluation_cases",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column(
            "dataset_id",
            sa.String(length=64),
            sa.ForeignKey("evaluation_datasets.dataset_id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column("version", sa.String(length=32), nullable=False),
        sa.Column("case_id", sa.String(length=128), nullable=False),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("category", sa.String(length=32), nullable=False),
        sa.Column("payload", sa.Text(), nullable=False),
        sa.UniqueConstraint("dataset_id", "version", "case_id", name="uq_eval_case"),
    )
    op.create_table(
        "evaluation_case_expectations",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column(
            "case_id",
            sa.String(length=128),
            sa.ForeignKey("evaluation_cases.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column("kind", sa.String(length=32), nullable=False),
        sa.Column("value", sa.Text(), nullable=False),
        sa.UniqueConstraint("case_id", "kind", "value", name="uq_eval_case_expectation"),
    )
    op.create_table(
        "runtime_configurations",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("config_version", sa.String(length=32), nullable=False, unique=True),
        sa.Column("payload", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_table(
        "runtime_adapter_registry",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("adapter_id", sa.String(length=64), nullable=False),
        sa.Column("version", sa.String(length=32), nullable=False),
        sa.Column("manifest", sa.Text(), nullable=False, server_default="{}"),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.UniqueConstraint("adapter_id", "version", name="uq_runtime_adapter_version"),
    )
    op.create_table(
        "evaluation_approvals",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("approval_id", sa.String(length=64), nullable=False, unique=True),
        sa.Column("plan_id", sa.String(length=64), nullable=False),
        sa.Column("project_id", sa.String(length=64), nullable=False, index=True),
        sa.Column("project_fingerprint", sa.String(length=64), nullable=False),
        sa.Column("dataset_id", sa.String(length=64), nullable=False),
        sa.Column("dataset_version", sa.String(length=32), nullable=False),
        sa.Column("runtime_config_version", sa.String(length=32), nullable=False),
        sa.Column("operation", sa.String(length=64), nullable=False),
        sa.Column("scope", sa.Text(), nullable=False, server_default="[]"),
        sa.Column("status", sa.String(length=16), nullable=False, server_default="PENDING"),
        sa.Column("requested_by", sa.String(length=64), nullable=False, server_default="cli"),
        sa.Column("requested_at", sa.String(length=64), nullable=False),
        sa.Column("approved_at", sa.String(length=64)),
        sa.Column("expires_at", sa.String(length=64), nullable=False),
        sa.Column("decision", sa.String(length=16), nullable=False, server_default=""),
        sa.Column("reason", sa.Text(), nullable=False, server_default=""),
        sa.Column("approved_by", sa.String(length=64), nullable=False, server_default=""),
    )
    op.create_table(
        "evaluation_environments",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("environment_fingerprint", sa.String(length=64), nullable=False, unique=True),
        sa.Column("execution_mode", sa.String(length=32), nullable=False),
        sa.Column("os", sa.String(length=64), nullable=False, server_default=""),
        sa.Column("python_version", sa.String(length=32), nullable=False, server_default=""),
        sa.Column("isolation_limited", sa.Boolean(), nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_table(
        "evaluation_runs",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("evaluation_run_id", sa.String(length=64), nullable=False, unique=True),
        sa.Column("project_id", sa.String(length=64), nullable=False, index=True),
        sa.Column("project_fingerprint", sa.String(length=64), nullable=False),
        sa.Column("standard_snapshot", sa.String(length=64), nullable=False, server_default=""),
        sa.Column("profile_snapshots", sa.Text(), nullable=False, server_default="[]"),
        sa.Column("dataset_id", sa.String(length=64), nullable=False),
        sa.Column("dataset_version", sa.String(length=32), nullable=False),
        sa.Column("runtime_config_version", sa.String(length=32), nullable=False),
        sa.Column("runtime_adapter", sa.String(length=64), nullable=False),
        sa.Column("approval_ids", sa.Text(), nullable=False, server_default="[]"),
        sa.Column("environment_fingerprint", sa.String(length=64), nullable=False, server_default=""),
        sa.Column("started_at", sa.DateTime(), nullable=False),
        sa.Column("completed_at", sa.DateTime()),
        sa.Column("status", sa.String(length=16), nullable=False, server_default="RUNNING"),
        sa.Column("case_counts", sa.Text(), nullable=False, server_default="{}"),
        sa.Column("gate_summary", sa.Text(), nullable=False, server_default="{}"),
        sa.Column("artifact_refs", sa.Text(), nullable=False, server_default="[]"),
        sa.Column("trace_completeness", sa.Float(), nullable=False, server_default="0"),
        sa.Column("deterministic_score", sa.Float(), nullable=False, server_default="0"),
        sa.Column("semantic_review_summary", sa.Text(), nullable=False, server_default="{}"),
        sa.Column("content_hash", sa.String(length=64), nullable=False),
    )
    op.create_table(
        "evaluation_case_runs",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column(
            "evaluation_run_id",
            sa.String(length=64),
            sa.ForeignKey("evaluation_runs.evaluation_run_id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column("case_run_id", sa.String(length=64), nullable=False, unique=True),
        sa.Column("case_id", sa.String(length=128), nullable=False),
        sa.Column("category", sa.String(length=32), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("exit_code", sa.Integer()),
        sa.Column("started_at", sa.DateTime(), nullable=False),
        sa.Column("completed_at", sa.DateTime()),
        sa.Column("duration_ms", sa.Float(), nullable=False, server_default="0"),
        sa.Column("trace_completeness", sa.Float(), nullable=False, server_default="0"),
        sa.Column("observations", sa.Text(), nullable=False, server_default="{}"),
        sa.Column("payload", sa.Text(), nullable=False, server_default="{}"),
        sa.UniqueConstraint("evaluation_run_id", "case_id", name="uq_eval_case_run"),
    )
    op.create_table(
        "evaluation_trace_events",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column(
            "evaluation_run_id",
            sa.String(length=64),
            sa.ForeignKey("evaluation_runs.evaluation_run_id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column(
            "case_run_id",
            sa.String(length=64),
            sa.ForeignKey("evaluation_case_runs.case_run_id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("event_id", sa.String(length=64), nullable=False),
        sa.Column("sequence", sa.Integer(), nullable=False),
        sa.Column("event_type", sa.String(length=32), nullable=False),
        sa.Column("actor", sa.String(length=64), nullable=False, server_default=""),
        sa.Column("operation", sa.String(length=128), nullable=False, server_default=""),
        sa.Column("input_summary", sa.Text(), nullable=False, server_default=""),
        sa.Column("output_summary", sa.Text(), nullable=False, server_default=""),
        sa.Column("duration_ms", sa.Float(), nullable=False, server_default="0"),
        sa.Column("status", sa.String(length=16), nullable=False, server_default="ok"),
        sa.Column("correlation_id", sa.String(length=64), nullable=False, server_default=""),
        sa.Column("parent_event_id", sa.String(length=64), nullable=False, server_default=""),
        sa.Column("artifact_refs", sa.Text(), nullable=False, server_default="[]"),
        sa.Column("redaction", sa.Text(), nullable=False, server_default=""),
        sa.Column("timestamp", sa.String(length=64), nullable=False),
        sa.UniqueConstraint("case_run_id", "sequence", name="uq_eval_trace_event"),
    )
    op.create_table(
        "evaluation_tool_calls",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column(
            "case_run_id",
            sa.String(length=64),
            sa.ForeignKey("evaluation_case_runs.case_run_id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column("tool", sa.String(length=128), nullable=False),
        sa.Column("arguments", sa.Text(), nullable=False, server_default="{}"),
        sa.Column("result", sa.Text(), nullable=False, server_default=""),
        sa.Column("retryable", sa.Boolean()),
        sa.Column("duration_ms", sa.Float(), nullable=False, server_default="0"),
    )
    op.create_table(
        "evaluation_retrieval_events",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column(
            "case_run_id",
            sa.String(length=64),
            sa.ForeignKey("evaluation_case_runs.case_run_id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column("query", sa.Text(), nullable=False, server_default=""),
        sa.Column("source", sa.Text(), nullable=False, server_default=""),
        sa.Column("score", sa.Float()),
    )
    op.create_table(
        "evaluation_state_snapshots",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column(
            "case_run_id",
            sa.String(length=64),
            sa.ForeignKey("evaluation_case_runs.case_run_id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column("phase", sa.String(length=16), nullable=False),
        sa.Column("state", sa.Text(), nullable=False, server_default="{}"),
        sa.Column("state_hash", sa.String(length=64), nullable=False),
    )
    op.create_table(
        "evaluation_metrics",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column(
            "case_run_id",
            sa.String(length=64),
            sa.ForeignKey("evaluation_case_runs.case_run_id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column("metric_id", sa.String(length=64), nullable=False),
        sa.Column("name", sa.String(length=128), nullable=False),
        sa.Column("value", sa.Float(), nullable=False, server_default="0"),
        sa.Column("unit", sa.String(length=32), nullable=False, server_default=""),
        sa.Column("available", sa.Boolean(), nullable=False, server_default="1"),
        sa.Column("source", sa.String(length=32), nullable=False, server_default="collector"),
        sa.UniqueConstraint("case_run_id", "metric_id", name="uq_eval_metric"),
    )
    op.create_table(
        "evaluation_scores",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column(
            "case_run_id",
            sa.String(length=64),
            sa.ForeignKey("evaluation_case_runs.case_run_id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column("scorer_id", sa.String(length=64), nullable=False),
        sa.Column("version", sa.String(length=32), nullable=False),
        sa.Column("score", sa.Float(), nullable=False, server_default="0"),
        sa.Column("passed", sa.Boolean(), nullable=False, server_default="0"),
        sa.Column("evidence", sa.Text(), nullable=False, server_default=""),
        sa.Column("status", sa.String(length=16), nullable=False, server_default="SCORED"),
        sa.UniqueConstraint("case_run_id", "scorer_id", name="uq_eval_score"),
    )
    op.create_table(
        "evaluation_gates",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column(
            "case_run_id",
            sa.String(length=64),
            sa.ForeignKey("evaluation_case_runs.case_run_id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column("gate_id", sa.String(length=64), nullable=False),
        sa.Column("gate_type", sa.String(length=32), nullable=False),
    )
    op.create_table(
        "evaluation_gate_results",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column(
            "case_run_id",
            sa.String(length=64),
            sa.ForeignKey("evaluation_case_runs.case_run_id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column("gate_id", sa.String(length=64), nullable=False),
        sa.Column("gate_type", sa.String(length=32), nullable=False),
        sa.Column("metric_id", sa.String(length=64), nullable=False, server_default=""),
        sa.Column("passed", sa.Boolean(), nullable=False, server_default="0"),
        sa.Column("blocking", sa.Boolean(), nullable=False, server_default="1"),
        sa.Column("reason", sa.Text(), nullable=False, server_default=""),
        sa.UniqueConstraint("case_run_id", "gate_id", name="uq_eval_gate_result"),
    )
    op.create_table(
        "semantic_reviews",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("review_id", sa.String(length=64), nullable=False, unique=True),
        sa.Column(
            "case_run_id",
            sa.String(length=64),
            sa.ForeignKey("evaluation_case_runs.case_run_id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column("reviewer_provider", sa.String(length=64), nullable=False),
        sa.Column("model", sa.String(length=128), nullable=False, server_default=""),
        sa.Column("prompt_version", sa.String(length=32), nullable=False),
        sa.Column("rubric_version", sa.String(length=32), nullable=False),
        sa.Column("dimensions", sa.Text(), nullable=False, server_default="{}"),
        sa.Column("score", sa.Float(), nullable=False, server_default="0"),
        sa.Column("confidence", sa.Float(), nullable=False, server_default="0"),
        sa.Column("evidence_refs", sa.Text(), nullable=False, server_default="[]"),
        sa.Column("concerns", sa.Text(), nullable=False, server_default="[]"),
        sa.Column("counterarguments", sa.Text(), nullable=False, server_default="[]"),
        sa.Column("status", sa.String(length=32), nullable=False),
    )
    op.create_table(
        "runtime_findings",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column(
            "evaluation_run_id",
            sa.String(length=64),
            sa.ForeignKey("evaluation_runs.evaluation_run_id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column("runtime_finding_id", sa.String(length=64), nullable=False),
        sa.Column("case_run_id", sa.String(length=64), nullable=False),
        sa.Column("rule_id", sa.String(length=64), nullable=False),
        sa.Column("rule_version", sa.String(length=32), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("severity", sa.String(length=16), nullable=False),
        sa.Column("confidence", sa.Float(), nullable=False, server_default="0"),
        sa.Column("title", sa.Text(), nullable=False, server_default=""),
        sa.Column("message", sa.Text(), nullable=False, server_default=""),
        sa.Column("trace_events", sa.Text(), nullable=False, server_default="[]"),
        sa.Column("artifacts", sa.Text(), nullable=False, server_default="[]"),
        sa.Column("metrics", sa.Text(), nullable=False, server_default="[]"),
        sa.Column("gate_results", sa.Text(), nullable=False, server_default="[]"),
        sa.Column("risk", sa.Text(), nullable=False, server_default=""),
        sa.Column("remediation", sa.Text(), nullable=False, server_default=""),
        sa.Column("detected_at", sa.String(length=64), nullable=False),
        sa.UniqueConstraint(
            "evaluation_run_id", "runtime_finding_id", name="uq_runtime_finding"
        ),
    )
    op.create_table(
        "evaluation_artifacts",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column(
            "case_run_id",
            sa.String(length=64),
            sa.ForeignKey("evaluation_case_runs.case_run_id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column("name", sa.String(length=128), nullable=False),
        sa.Column("mime", sa.String(length=64), nullable=False, server_default="text/plain"),
        sa.Column("size", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("sha256", sa.String(length=64), nullable=False),
        sa.Column("local_path", sa.Text(), nullable=False, server_default=""),
        sa.Column("sensitive", sa.Boolean(), nullable=False, server_default="0"),
        sa.UniqueConstraint("case_run_id", "name", name="uq_eval_artifact"),
    )
    op.create_table(
        "evaluation_reports",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column(
            "evaluation_run_id",
            sa.String(length=64),
            sa.ForeignKey("evaluation_runs.evaluation_run_id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column("format", sa.String(length=16), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.UniqueConstraint("evaluation_run_id", "format", name="uq_eval_report_format"),
    )
    op.create_table(
        "evaluation_comparisons",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("old_run_id", sa.String(length=64), nullable=False),
        sa.Column("new_run_id", sa.String(length=64), nullable=False),
        sa.Column("payload", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.UniqueConstraint("old_run_id", "new_run_id", name="uq_eval_comparison"),
    )
    op.create_table(
        "evaluation_diagnostics",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column(
            "evaluation_run_id",
            sa.String(length=64),
            sa.ForeignKey("evaluation_runs.evaluation_run_id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column("case_run_id", sa.String(length=64), nullable=False, server_default=""),
        sa.Column("level", sa.String(length=16), nullable=False, server_default="WARN"),
        sa.Column("code", sa.String(length=64), nullable=False, server_default=""),
        sa.Column("message", sa.Text(), nullable=False, server_default=""),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )


def downgrade() -> None:
    for table in (
        "evaluation_diagnostics",
        "evaluation_comparisons",
        "evaluation_reports",
        "evaluation_artifacts",
        "runtime_findings",
        "semantic_reviews",
        "evaluation_gate_results",
        "evaluation_gates",
        "evaluation_scores",
        "evaluation_metrics",
        "evaluation_state_snapshots",
        "evaluation_retrieval_events",
        "evaluation_tool_calls",
        "evaluation_trace_events",
        "evaluation_case_runs",
        "evaluation_runs",
        "evaluation_environments",
        "evaluation_approvals",
        "runtime_adapter_registry",
        "runtime_configurations",
        "evaluation_case_expectations",
        "evaluation_cases",
        "evaluation_dataset_versions",
        "evaluation_datasets",
    ):
        op.drop_table(table)
