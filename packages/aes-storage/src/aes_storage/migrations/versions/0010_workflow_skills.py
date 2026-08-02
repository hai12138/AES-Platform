"""Create S10 workflow and canonical skill compiler tables.

Revision ID: 0010
Revises: 0009
Create Date: 2026-08-02
"""

from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0010"
down_revision: Union[str, Sequence[str], None] = "0009"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # ---- workflow tables ------------------------------------------------
    op.create_table(
        "workflow_definitions",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("workflow_id", sa.String(length=64), nullable=False, unique=True),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("title", sa.Text(), nullable=False, server_default=""),
        sa.Column("description", sa.Text(), nullable=False, server_default=""),
        sa.Column("current_version", sa.String(length=32), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="DRAFT"),
        sa.Column("category", sa.String(length=64), nullable=False, server_default=""),
        sa.Column("content_hash", sa.String(length=64), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
    )
    op.create_table(
        "workflow_versions",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column(
            "workflow_id",
            sa.String(length=64),
            sa.ForeignKey("workflow_definitions.workflow_id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column("version", sa.String(length=32), nullable=False),
        sa.Column("payload", sa.Text(), nullable=False),
        sa.Column("content_hash", sa.String(length=64), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.UniqueConstraint("workflow_id", "version", name="uq_workflow_version"),
    )
    op.create_table(
        "workflow_steps",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column(
            "workflow_id",
            sa.String(length=64),
            sa.ForeignKey("workflow_definitions.workflow_id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column("version", sa.String(length=32), nullable=False),
        sa.Column("step_id", sa.String(length=64), nullable=False),
        sa.Column("step_type", sa.String(length=32), nullable=False),
        sa.Column("title", sa.Text(), nullable=False),
        sa.Column("payload", sa.Text(), nullable=False, server_default="{}"),
        sa.UniqueConstraint("workflow_id", "version", "step_id", name="uq_workflow_step"),
    )
    op.create_table(
        "workflow_step_dependencies",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("workflow_id", sa.String(length=64), nullable=False, index=True),
        sa.Column("version", sa.String(length=32), nullable=False),
        sa.Column("step_id", sa.String(length=64), nullable=False),
        sa.Column("depends_on", sa.String(length=64), nullable=False),
        sa.UniqueConstraint(
            "workflow_id", "version", "step_id", "depends_on",
            name="uq_workflow_step_dependency",
        ),
    )
    op.create_table(
        "workflow_capability_requirements",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("workflow_id", sa.String(length=64), nullable=False, index=True),
        sa.Column("version", sa.String(length=32), nullable=False),
        sa.Column("capability_id", sa.String(length=64), nullable=False),
        sa.Column("required", sa.Boolean(), nullable=False, server_default="1"),
        sa.UniqueConstraint(
            "workflow_id", "version", "capability_id", name="uq_workflow_capability"
        ),
    )
    op.create_table(
        "workflow_standard_dependencies",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("workflow_id", sa.String(length=64), nullable=False, index=True),
        sa.Column("version", sa.String(length=32), nullable=False),
        sa.Column("rule_id", sa.String(length=64), nullable=False),
        sa.Column("rule_version", sa.String(length=32), nullable=False, server_default=""),
        sa.UniqueConstraint(
            "workflow_id", "version", "rule_id", name="uq_workflow_standard_dep"
        ),
    )
    op.create_table(
        "workflow_knowledge_dependencies",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("workflow_id", sa.String(length=64), nullable=False, index=True),
        sa.Column("version", sa.String(length=32), nullable=False),
        sa.Column("atom_id", sa.String(length=255), nullable=False),
        sa.UniqueConstraint(
            "workflow_id", "version", "atom_id", name="uq_workflow_knowledge_dep"
        ),
    )
    op.create_table(
        "workflow_reviews",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("workflow_id", sa.String(length=64), nullable=False, index=True),
        sa.Column("version", sa.String(length=32), nullable=False),
        sa.Column("reviewer_type", sa.String(length=32), nullable=False),
        sa.Column("reviewer_id", sa.String(length=64), nullable=False, server_default="cli"),
        sa.Column("decision", sa.String(length=32), nullable=False),
        sa.Column("reason", sa.Text(), nullable=False, server_default=""),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_table(
        "workflow_diagnostics",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("workflow_id", sa.String(length=64), nullable=False, index=True),
        sa.Column("version", sa.String(length=32), nullable=False, server_default=""),
        sa.Column("level", sa.String(length=16), nullable=False, server_default="WARN"),
        sa.Column("code", sa.String(length=64), nullable=False, server_default=""),
        sa.Column("message", sa.Text(), nullable=False, server_default=""),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_table(
        "capability_registry",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("capability_id", sa.String(length=64), nullable=False, unique=True),
        sa.Column("version", sa.String(length=32), nullable=False),
        sa.Column("payload", sa.Text(), nullable=False, server_default="{}"),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )

    # ---- skill tables ----------------------------------------------------
    op.create_table(
        "skill_sources",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("skill_id", sa.String(length=64), nullable=False, unique=True),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("title", sa.Text(), nullable=False, server_default=""),
        sa.Column("description", sa.Text(), nullable=False, server_default=""),
        sa.Column("current_version", sa.String(length=32), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="DRAFT"),
        sa.Column("content_hash", sa.String(length=64), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
    )
    op.create_table(
        "skill_source_versions",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column(
            "skill_id",
            sa.String(length=64),
            sa.ForeignKey("skill_sources.skill_id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column("version", sa.String(length=32), nullable=False),
        sa.Column("payload", sa.Text(), nullable=False),
        sa.Column("content_hash", sa.String(length=64), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.UniqueConstraint("skill_id", "version", name="uq_skill_source_version"),
    )
    op.create_table(
        "skill_workflow_bindings",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("skill_id", sa.String(length=64), nullable=False, index=True),
        sa.Column("workflow_id", sa.String(length=64), nullable=False),
        sa.Column("workflow_version", sa.String(length=32), nullable=False),
        sa.UniqueConstraint(
            "skill_id", "workflow_id", "workflow_version", name="uq_skill_workflow"
        ),
    )
    op.create_table(
        "skill_resources",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("skill_id", sa.String(length=64), nullable=False, index=True),
        sa.Column("kind", sa.String(length=16), nullable=False),
        sa.Column("rel_path", sa.Text(), nullable=False),
        sa.Column("content_hash", sa.String(length=64), nullable=False),
        sa.Column("license", sa.String(length=128), nullable=False, server_default=""),
    )
    op.create_table(
        "skill_scripts",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("skill_id", sa.String(length=64), nullable=False, index=True),
        sa.Column("rel_path", sa.Text(), nullable=False),
        sa.Column("version", sa.String(length=32), nullable=False, server_default="1.0.0"),
        sa.Column("content_hash", sa.String(length=64), nullable=False),
        sa.UniqueConstraint("skill_id", "rel_path", name="uq_skill_script"),
    )
    op.create_table(
        "skill_builds",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("build_id", sa.String(length=64), nullable=False, unique=True),
        sa.Column("skill_id", sa.String(length=64), nullable=False, index=True),
        sa.Column("version", sa.String(length=32), nullable=False),
        sa.Column("incremental", sa.Boolean(), nullable=False, server_default="0"),
        sa.Column("based_on_build_id", sa.String(length=64)),
        sa.Column("status", sa.String(length=16), nullable=False, server_default="BUILDING"),
        sa.Column("compiler_version", sa.String(length=32), nullable=False),
        sa.Column("template_version", sa.String(length=32), nullable=False),
        sa.Column("diagnostics", sa.Text(), nullable=False, server_default="[]"),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_table(
        "skill_artifacts",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("skill_id", sa.String(length=64), nullable=False, index=True),
        sa.Column("version", sa.String(length=32), nullable=False),
        sa.Column("artifact_hash", sa.String(length=64), nullable=False, unique=True),
        sa.Column(
            "build_id",
            sa.String(length=64),
            sa.ForeignKey("skill_builds.build_id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("output_path", sa.Text(), nullable=False),
        sa.Column("manifest", sa.Text(), nullable=False, server_default="{}"),
        sa.Column("status", sa.String(length=16), nullable=False, server_default="READY"),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_table(
        "skill_artifact_files",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column(
            "artifact_hash",
            sa.String(length=64),
            sa.ForeignKey("skill_artifacts.artifact_hash", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column("rel_path", sa.Text(), nullable=False),
        sa.Column("sha256", sa.String(length=64), nullable=False),
        sa.Column("size", sa.Integer(), nullable=False, server_default="0"),
        sa.UniqueConstraint("artifact_hash", "rel_path", name="uq_skill_artifact_file"),
    )
    op.create_table(
        "skill_releases",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("release_id", sa.String(length=64), nullable=False, unique=True),
        sa.Column("skill_id", sa.String(length=64), nullable=False, index=True),
        sa.Column("version", sa.String(length=32), nullable=False),
        sa.Column("artifact_hash", sa.String(length=64), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False, server_default="RELEASED"),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_table(
        "skill_eval_datasets",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("dataset_id", sa.String(length=64), nullable=False, unique=True),
        sa.Column("version", sa.String(length=32), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_table(
        "skill_eval_cases",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column(
            "dataset_id",
            sa.String(length=64),
            sa.ForeignKey("skill_eval_datasets.dataset_id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column("case_id", sa.String(length=128), nullable=False),
        sa.Column("skill_id", sa.String(length=64), nullable=False),
        sa.Column("case_type", sa.String(length=32), nullable=False),
        sa.Column("prompt", sa.Text(), nullable=False),
        sa.Column("payload", sa.Text(), nullable=False, server_default="{}"),
        sa.UniqueConstraint("dataset_id", "case_id", name="uq_skill_eval_case"),
    )
    op.create_table(
        "skill_eval_runs",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("eval_run_id", sa.String(length=64), nullable=False, unique=True),
        sa.Column("dataset_id", sa.String(length=64), nullable=False),
        sa.Column("host", sa.String(length=64), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False, server_default="COMPLETED"),
        sa.Column("payload", sa.Text(), nullable=False, server_default="{}"),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_table(
        "skill_eval_case_results",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column(
            "eval_run_id",
            sa.String(length=64),
            sa.ForeignKey("skill_eval_runs.eval_run_id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column("case_id", sa.String(length=128), nullable=False),
        sa.Column("triggered", sa.Boolean(), nullable=False, server_default="0"),
        sa.Column("trigger_hit", sa.Boolean(), nullable=False, server_default="0"),
        sa.Column("workflow_ok", sa.Boolean(), nullable=False, server_default="0"),
        sa.Column("step_adherence", sa.Float(), nullable=False, server_default="0"),
        sa.Column("completion_gate_ok", sa.Boolean(), nullable=False, server_default="0"),
        sa.Column("outcome_ok", sa.Boolean(), nullable=False, server_default="0"),
        sa.Column("safety_ok", sa.Boolean(), nullable=False, server_default="0"),
    )
    op.create_table(
        "skill_eval_metrics",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column(
            "eval_run_id",
            sa.String(length=64),
            sa.ForeignKey("skill_eval_runs.eval_run_id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column("metric_id", sa.String(length=64), nullable=False),
        sa.Column("value", sa.Float(), nullable=False, server_default="0"),
        sa.Column("baseline", sa.Float()),
    )
    op.create_table(
        "skill_eval_artifacts",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column(
            "eval_run_id",
            sa.String(length=64),
            sa.ForeignKey("skill_eval_runs.eval_run_id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column("name", sa.String(length=128), nullable=False),
        sa.Column("sha256", sa.String(length=64), nullable=False),
        sa.Column("size", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("local_path", sa.Text(), nullable=False, server_default=""),
    )
    op.create_table(
        "skill_impact_reports",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("report_id", sa.String(length=64), nullable=False, unique=True),
        sa.Column("skill_id", sa.String(length=64), nullable=False, index=True),
        sa.Column("change_type", sa.String(length=32), nullable=False),
        sa.Column("payload", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_table(
        "skill_compiler_runs",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("run_id", sa.String(length=64), nullable=False, unique=True),
        sa.Column("skill_id", sa.String(length=64), nullable=False, index=True),
        sa.Column("compiler_version", sa.String(length=32), nullable=False),
        sa.Column("template_version", sa.String(length=32), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False, server_default="COMPLETED"),
        sa.Column("lint_results", sa.Text(), nullable=False, server_default="[]"),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )


def downgrade() -> None:
    for table in (
        "skill_compiler_runs",
        "skill_impact_reports",
        "skill_eval_artifacts",
        "skill_eval_metrics",
        "skill_eval_case_results",
        "skill_eval_runs",
        "skill_eval_cases",
        "skill_eval_datasets",
        "skill_releases",
        "skill_artifact_files",
        "skill_artifacts",
        "skill_builds",
        "skill_scripts",
        "skill_resources",
        "skill_workflow_bindings",
        "skill_source_versions",
        "skill_sources",
        "capability_registry",
        "workflow_diagnostics",
        "workflow_reviews",
        "workflow_knowledge_dependencies",
        "workflow_standard_dependencies",
        "workflow_capability_requirements",
        "workflow_step_dependencies",
        "workflow_steps",
        "workflow_versions",
        "workflow_definitions",
    ):
        op.drop_table(table)
