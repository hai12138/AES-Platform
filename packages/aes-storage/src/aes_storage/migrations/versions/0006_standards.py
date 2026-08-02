"""Create S6 standards and governance tables.

Revision ID: 0006
Revises: 0005
Create Date: 2026-08-02
"""

from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0006"
down_revision: Union[str, Sequence[str], None] = "0005"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "rule_candidates",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("version", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("title", sa.Text(), nullable=False),
        sa.Column("summary", sa.Text(), nullable=False, server_default=""),
        sa.Column("description", sa.Text(), nullable=False, server_default=""),
        sa.Column("proposed_level", sa.String(length=16), nullable=False),
        sa.Column("proposed_status", sa.String(length=32), nullable=False),
        sa.Column("category", sa.String(length=128), nullable=False, server_default=""),
        sa.Column("domain", sa.String(length=16), nullable=False, index=True),
        sa.Column("rationale", sa.Text(), nullable=False),
        sa.Column("applies_to", sa.Text(), nullable=False, server_default=""),
        sa.Column("requirements", sa.Text(), nullable=False, server_default="[]"),
        sa.Column("prohibited_behaviors", sa.Text(), nullable=False, server_default="[]"),
        sa.Column("risk_if_violated", sa.Text(), nullable=False, server_default=""),
        sa.Column("remediation", sa.Text(), nullable=False, server_default=""),
        sa.Column("verification_spec", sa.Text(), nullable=False, server_default="{}"),
        sa.Column("source_knowledge", sa.Text(), nullable=False, server_default="[]"),
        sa.Column("source_experiments", sa.Text(), nullable=False, server_default="[]"),
        sa.Column("source_rules", sa.Text(), nullable=False, server_default="[]"),
        sa.Column("evidence_level", sa.String(length=4), nullable=False, index=True),
        sa.Column("evidence_assessment", sa.Text(), nullable=False, server_default="{}"),
        sa.Column("generation_method", sa.String(length=32), nullable=False),
        sa.Column("compiler_id", sa.String(length=128), nullable=False),
        sa.Column("compiler_version", sa.String(length=32), nullable=False),
        sa.Column("model_provider", sa.String(length=128)),
        sa.Column("model_name", sa.String(length=128)),
        sa.Column("prompt_version", sa.String(length=32)),
        sa.Column("confidence", sa.Float(), nullable=False, server_default="0"),
        sa.Column("review_status", sa.String(length=32), nullable=False, index=True),
        sa.Column("review_reason", sa.Text()),
        sa.Column("parameters", sa.Text(), nullable=False, server_default="{}"),
        sa.Column("dependencies", sa.Text(), nullable=False, server_default="[]"),
        sa.Column("conflicts", sa.Text(), nullable=False, server_default="[]"),
        sa.Column("content_hash", sa.String(length=64), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
    )
    op.create_table(
        "rule_candidate_versions",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column(
            "candidate_id",
            sa.String(length=64),
            sa.ForeignKey("rule_candidates.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("content_hash", sa.String(length=64), nullable=False),
        sa.Column("change_kind", sa.String(length=32), nullable=False, server_default="ADDED"),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.UniqueConstraint("candidate_id", "version", name="uq_rule_candidate_version"),
    )
    op.create_table(
        "rule_candidate_sources",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column(
            "candidate_id",
            sa.String(length=64),
            sa.ForeignKey("rule_candidates.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column("source_kind", sa.String(length=32), nullable=False),
        sa.Column("source_id", sa.String(length=255), nullable=False),
        sa.Column("role", sa.String(length=32), nullable=False, server_default="SUPPORTING"),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.UniqueConstraint(
            "candidate_id", "source_kind", "source_id", name="uq_candidate_source"
        ),
    )
    op.create_table(
        "evidence_assessments",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("target_type", sa.String(length=32), nullable=False),
        sa.Column("target_id", sa.String(length=255), nullable=False),
        sa.Column("evidence_level", sa.String(length=4), nullable=False),
        sa.Column("atom_sources", sa.Text(), nullable=False, server_default="[]"),
        sa.Column("experiment_sources", sa.Text(), nullable=False, server_default="[]"),
        sa.Column("project_validation_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("detail", sa.Text(), nullable=False, server_default="{}"),
        sa.Column("review_status", sa.String(length=32), nullable=False, server_default="GENERATED"),
        sa.Column("calculated_at", sa.DateTime(), nullable=False),
        sa.UniqueConstraint("target_type", "target_id", name="uq_evidence_assessment_target"),
    )
    op.create_table(
        "standard_rules",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("rule_id", sa.String(length=64), nullable=False, unique=True, index=True),
        sa.Column("current_version", sa.String(length=32), nullable=False),
        sa.Column("title", sa.Text(), nullable=False),
        sa.Column("description", sa.Text(), nullable=False, server_default=""),
        sa.Column("level", sa.String(length=16), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False, index=True),
        sa.Column("category", sa.String(length=128), nullable=False, server_default=""),
        sa.Column("domain", sa.String(length=16), nullable=False, index=True),
        sa.Column("scope", sa.Text(), nullable=False, server_default=""),
        sa.Column("applies_to", sa.Text(), nullable=False, server_default=""),
        sa.Column("requirement", sa.Text(), nullable=False, server_default=""),
        sa.Column("rationale", sa.Text(), nullable=False, server_default=""),
        sa.Column("risk", sa.Text(), nullable=False, server_default=""),
        sa.Column("remediation", sa.Text(), nullable=False, server_default=""),
        sa.Column("verification", sa.Text(), nullable=False, server_default="{}"),
        sa.Column("evidence_level", sa.String(length=4), nullable=False),
        sa.Column("provenance", sa.Text(), nullable=False, server_default="{}"),
        sa.Column("parameters", sa.Text(), nullable=False, server_default="{}"),
        sa.Column("dependencies", sa.Text(), nullable=False, server_default="[]"),
        sa.Column("conflicts", sa.Text(), nullable=False, server_default="[]"),
        sa.Column("exceptions", sa.Text(), nullable=False, server_default="[]"),
        sa.Column("evidence_refs", sa.Text(), nullable=False, server_default="[]"),
        sa.Column("candidate_refs", sa.Text(), nullable=False, server_default="[]"),
        sa.Column("supersedes", sa.Text(), nullable=False, server_default="[]"),
        sa.Column("superseded_by", sa.String(length=64)),
        sa.Column("introduced_in", sa.String(length=32)),
        sa.Column("deprecated_in", sa.String(length=32)),
        sa.Column("removed_in", sa.String(length=32)),
        sa.Column("maintainer", sa.String(length=128), nullable=False, server_default="aes"),
        sa.Column("reviewed_at", sa.DateTime()),
        sa.Column("content_hash", sa.String(length=64), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
    )
    op.create_table(
        "standard_rule_versions",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column(
            "rule_id",
            sa.String(length=64),
            sa.ForeignKey("standard_rules.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column("version", sa.String(length=32), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("content_hash", sa.String(length=64), nullable=False),
        sa.Column("change_kind", sa.String(length=32), nullable=False, server_default="ADDED"),
        sa.Column("published", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.UniqueConstraint("rule_id", "version", name="uq_standard_rule_version"),
    )
    op.create_table(
        "rule_verification_specs",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column(
            "rule_id",
            sa.String(length=64),
            sa.ForeignKey("standard_rules.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("version", sa.String(length=32), nullable=False),
        sa.Column("verification_type", sa.String(length=32), nullable=False),
        sa.Column("spec", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.UniqueConstraint("rule_id", "version", name="uq_rule_verification_spec"),
    )
    op.create_table(
        "rule_parameters",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column(
            "rule_id",
            sa.String(length=64),
            sa.ForeignKey("standard_rules.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("version", sa.String(length=32), nullable=False),
        sa.Column("name", sa.String(length=128), nullable=False),
        sa.Column("param_type", sa.String(length=32), nullable=False, server_default="integer"),
        sa.Column("default", sa.Text(), nullable=False, server_default="null"),
        sa.Column("minimum", sa.Float()),
        sa.Column("maximum", sa.Float()),
        sa.Column("unit", sa.String(length=64)),
        sa.Column("source", sa.String(length=32), nullable=False, server_default="rule"),
        sa.Column("description", sa.Text(), nullable=False, server_default=""),
        sa.UniqueConstraint("rule_id", "version", "name", name="uq_rule_parameter"),
    )
    op.create_table(
        "rule_dependencies",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column(
            "rule_id",
            sa.String(length=64),
            sa.ForeignKey("standard_rules.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column("depends_on", sa.String(length=64), nullable=False),
        sa.Column("relation", sa.String(length=32), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.UniqueConstraint("rule_id", "depends_on", "relation", name="uq_rule_dependency"),
    )
    op.create_table(
        "rule_conflicts",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column(
            "rule_id",
            sa.String(length=64),
            sa.ForeignKey("standard_rules.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column("conflicts_with", sa.String(length=64), nullable=False),
        sa.Column("conflict_type", sa.String(length=32), nullable=False),
        sa.Column("description", sa.Text(), nullable=False, server_default=""),
        sa.Column("resolution_status", sa.String(length=32), nullable=False, server_default="OPEN"),
        sa.Column("resolution_note", sa.Text(), nullable=False, server_default=""),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.UniqueConstraint(
            "rule_id", "conflicts_with", "conflict_type", name="uq_rule_conflict"
        ),
    )
    op.create_table(
        "rule_reviews",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("target_type", sa.String(length=32), nullable=False),
        sa.Column("target_id", sa.String(length=255), nullable=False, index=True),
        sa.Column("decision", sa.String(length=32), nullable=False),
        sa.Column("reviewer_id", sa.String(length=128), nullable=False),
        sa.Column("reviewer_type", sa.String(length=32), nullable=False, server_default="HUMAN"),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("rule_id", sa.String(length=128)),
        sa.Column("evidence_level_before", sa.String(length=4)),
        sa.Column("evidence_level_after", sa.String(length=4)),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_table(
        "profiles",
        sa.Column("id", sa.String(length=128), primary_key=True),
        sa.Column("profile_id", sa.String(length=128), nullable=False, unique=True),
        sa.Column("current_version", sa.String(length=32), nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("title", sa.Text(), nullable=False, server_default=""),
        sa.Column("description", sa.Text(), nullable=False, server_default=""),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="DRAFT"),
        sa.Column("base_profiles", sa.Text(), nullable=False, server_default="[]"),
        sa.Column("enabled_rule_scopes", sa.Text(), nullable=False, server_default="[]"),
        sa.Column("rules", sa.Text(), nullable=False, server_default="[]"),
        sa.Column("excludes", sa.Text(), nullable=False, server_default="[]"),
        sa.Column("rule_parameters", sa.Text(), nullable=False, server_default="{}"),
        sa.Column("protected_rule_scope", sa.Text(), nullable=False, server_default="[]"),
        sa.Column("required_capabilities", sa.Text(), nullable=False, server_default="[]"),
        sa.Column("recommended_skills", sa.Text(), nullable=False, server_default="[]"),
        sa.Column("required_evaluations", sa.Text(), nullable=False, server_default="[]"),
        sa.Column("conflict_resolutions", sa.Text(), nullable=False, server_default="[]"),
        sa.Column("templates", sa.Text(), nullable=False, server_default="[]"),
        sa.Column("content_hash", sa.String(length=64), nullable=False),
        sa.Column("introduced_in", sa.String(length=32)),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
    )
    op.create_table(
        "profile_versions",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column(
            "profile_id",
            sa.String(length=128),
            sa.ForeignKey("profiles.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column("version", sa.String(length=32), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("content_hash", sa.String(length=64), nullable=False),
        sa.Column("published", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.UniqueConstraint("profile_id", "version", name="uq_profile_version"),
    )
    op.create_table(
        "profile_rules",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column(
            "profile_id",
            sa.String(length=128),
            sa.ForeignKey("profiles.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("version", sa.String(length=32), nullable=False),
        sa.Column("rule_id", sa.String(length=64), nullable=False),
        sa.Column("source", sa.String(length=32), nullable=False, server_default="explicit"),
        sa.UniqueConstraint("profile_id", "version", "rule_id", name="uq_profile_rule"),
    )
    op.create_table(
        "profile_parameters",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column(
            "profile_id",
            sa.String(length=128),
            sa.ForeignKey("profiles.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("version", sa.String(length=32), nullable=False),
        sa.Column("rule_id", sa.String(length=64), nullable=False),
        sa.Column("name", sa.String(length=128), nullable=False),
        sa.Column("value", sa.Text(), nullable=False),
        sa.UniqueConstraint(
            "profile_id", "version", "rule_id", "name", name="uq_profile_parameter"
        ),
    )
    op.create_table(
        "standard_releases",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("release_id", sa.String(length=64), nullable=False, unique=True),
        sa.Column("version", sa.String(length=32), nullable=False, unique=True),
        sa.Column("title", sa.Text(), nullable=False),
        sa.Column("description", sa.Text(), nullable=False, server_default=""),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="DRAFT"),
        sa.Column("rule_ids", sa.Text(), nullable=False, server_default="[]"),
        sa.Column("profile_ids", sa.Text(), nullable=False, server_default="[]"),
        sa.Column("snapshot_id", sa.String(length=64)),
        sa.Column("content_hash", sa.String(length=64), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_table(
        "standard_snapshots",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("snapshot_id", sa.String(length=64), nullable=False, unique=True),
        sa.Column("release_version", sa.String(length=32), nullable=False),
        sa.Column("rules", sa.Text(), nullable=False),
        sa.Column("profiles", sa.Text(), nullable=False),
        sa.Column("content_hash", sa.String(length=64), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_table(
        "standard_snapshot_rules",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column(
            "snapshot_id",
            sa.String(length=64),
            sa.ForeignKey("standard_snapshots.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column("rule_id", sa.String(length=64), nullable=False),
        sa.Column("rule_version", sa.String(length=32), nullable=False),
        sa.UniqueConstraint("snapshot_id", "rule_id", name="uq_snapshot_rule"),
    )
    op.create_table(
        "standard_exceptions",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("exception_id", sa.String(length=64), nullable=False, unique=True),
        sa.Column(
            "rule_id",
            sa.String(length=64),
            sa.ForeignKey("standard_rules.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column("rule_version", sa.String(length=32), nullable=False),
        sa.Column("scope", sa.Text(), nullable=False),
        sa.Column("project_id", sa.String(length=255)),
        sa.Column("profile_id", sa.String(length=128)),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("evidence", sa.Text(), nullable=False, server_default=""),
        sa.Column("risk_acceptance", sa.Text(), nullable=False, server_default=""),
        sa.Column("approved_by", sa.String(length=128), nullable=False, server_default=""),
        sa.Column("compensating_controls", sa.Text(), nullable=False, server_default="[]"),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="REQUESTED"),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("expires_at", sa.DateTime()),
        sa.Column("review_at", sa.DateTime()),
    )
    op.create_table(
        "standard_migrations",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("migration_id", sa.String(length=64), nullable=False, unique=True),
        sa.Column("from_standard", sa.String(length=32), nullable=False),
        sa.Column("to_standard", sa.String(length=32), nullable=False),
        sa.Column("manifest", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_table(
        "governance_diagnostics",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("level", sa.String(length=32), nullable=False),
        sa.Column("code", sa.String(length=64), nullable=False),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column("target_type", sa.String(length=32)),
        sa.Column("target_id", sa.String(length=255)),
        sa.Column("meta", sa.Text(), nullable=False, server_default="{}"),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_table(
        "standards_compiler_runs",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("compiler_version", sa.String(length=32), nullable=False),
        sa.Column("prompt_version", sa.String(length=32), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("input_hash", sa.String(length=64), nullable=False),
        sa.Column("output_hash", sa.String(length=64)),
        sa.Column("counts", sa.Text(), nullable=False, server_default="{}"),
        sa.Column("diagnostics", sa.Text(), nullable=False, server_default="[]"),
        sa.Column("incremental", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("based_on_run_id", sa.String(length=64)),
        sa.Column("started_at", sa.DateTime(), nullable=False),
        sa.Column("completed_at", sa.DateTime()),
    )


def downgrade() -> None:
    op.drop_table("standards_compiler_runs")
    op.drop_table("governance_diagnostics")
    op.drop_table("standard_migrations")
    op.drop_table("standard_exceptions")
    op.drop_table("standard_snapshot_rules")
    op.drop_table("standard_snapshots")
    op.drop_table("standard_releases")
    op.drop_table("profile_parameters")
    op.drop_table("profile_rules")
    op.drop_table("profile_versions")
    op.drop_table("profiles")
    op.drop_table("rule_reviews")
    op.drop_table("rule_conflicts")
    op.drop_table("rule_dependencies")
    op.drop_table("rule_parameters")
    op.drop_table("rule_verification_specs")
    op.drop_table("standard_rule_versions")
    op.drop_table("standard_rules")
    op.drop_table("evidence_assessments")
    op.drop_table("rule_candidate_sources")
    op.drop_table("rule_candidate_versions")
    op.drop_table("rule_candidates")
