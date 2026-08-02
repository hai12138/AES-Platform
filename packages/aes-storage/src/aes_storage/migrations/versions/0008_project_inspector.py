"""Create S8 project inspector and static validator tables.

Revision ID: 0008
Revises: 0007
Create Date: 2026-08-02
"""

from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0008"
down_revision: Union[str, Sequence[str], None] = "0007"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # ---- inspector tables ------------------------------------------------
    op.create_table(
        "projects",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("project_id", sa.String(length=64), nullable=False, unique=True),
        sa.Column("name", sa.String(length=255), nullable=False, server_default=""),
        sa.Column("root_ref", sa.Text(), nullable=False, server_default=""),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
    )
    op.create_table(
        "project_instances",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column(
            "project_id",
            sa.String(length=64),
            sa.ForeignKey("projects.project_id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column("instance_id", sa.String(length=64), nullable=False),
        sa.Column("root_path_hash", sa.String(length=64), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.UniqueConstraint("project_id", "instance_id", name="uq_project_instance"),
    )
    op.create_table(
        "project_scans",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("scan_id", sa.String(length=64), nullable=False, unique=True),
        sa.Column(
            "project_id",
            sa.String(length=64),
            sa.ForeignKey("projects.project_id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column("scan_version", sa.String(length=16), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False, server_default="COMPLETED"),
        sa.Column("partial", sa.Boolean(), nullable=False, server_default="0"),
        sa.Column("interrupt_reason", sa.Text(), nullable=False, server_default=""),
        sa.Column("file_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("total_bytes", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("content_fingerprint", sa.String(length=64), nullable=False),
        sa.Column("detector_versions", sa.Text(), nullable=False, server_default="{}"),
        sa.Column("skipped", sa.Text(), nullable=False, server_default="[]"),
        sa.Column("scanned_at", sa.DateTime(), nullable=False),
    )
    op.create_table(
        "project_files",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column(
            "scan_id",
            sa.String(length=64),
            sa.ForeignKey("project_scans.scan_id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column("rel_path", sa.Text(), nullable=False),
        sa.Column("size", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("is_binary", sa.Boolean(), nullable=False, server_default="0"),
        sa.Column("invalid_utf8", sa.Boolean(), nullable=False, server_default="0"),
        sa.Column("language_hint", sa.String(length=32), nullable=False, server_default=""),
        sa.Column("depth", sa.Integer(), nullable=False, server_default="0"),
        sa.UniqueConstraint("scan_id", "rel_path", name="uq_project_file"),
    )
    op.create_table(
        "project_file_fingerprints",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column(
            "scan_id",
            sa.String(length=64),
            sa.ForeignKey("project_scans.scan_id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column("rel_path", sa.Text(), nullable=False),
        sa.Column("fingerprint", sa.String(length=64), nullable=False),
        sa.Column("permissions_risk", sa.Boolean(), nullable=False, server_default="0"),
        sa.Column("is_sensitive", sa.Boolean(), nullable=False, server_default="0"),
        sa.Column("sensitive_kind", sa.String(length=32), nullable=False, server_default=""),
        sa.UniqueConstraint("scan_id", "rel_path", name="uq_project_fingerprint"),
    )
    op.create_table(
        "detector_registry",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("detector_id", sa.String(length=64), nullable=False),
        sa.Column("version", sa.String(length=32), nullable=False),
        sa.Column("capability", sa.String(length=128), nullable=False, server_default=""),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.UniqueConstraint("detector_id", "version", name="uq_detector_version"),
    )
    op.create_table(
        "detections",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column(
            "scan_id",
            sa.String(length=64),
            sa.ForeignKey("project_scans.scan_id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column("detection_id", sa.String(length=64), nullable=False),
        sa.Column("detector_id", sa.String(length=64), nullable=False),
        sa.Column("detector_version", sa.String(length=32), nullable=False),
        sa.Column("capability", sa.String(length=128), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("confidence", sa.Float(), nullable=False, server_default="0"),
        sa.Column("evidence", sa.Text(), nullable=False, server_default=""),
        sa.Column("files", sa.Text(), nullable=False, server_default="[]"),
        sa.Column("locations", sa.Text(), nullable=False, server_default="[]"),
        sa.Column("reason", sa.Text(), nullable=False, server_default=""),
        sa.Column("alternatives", sa.Text(), nullable=False, server_default="[]"),
        sa.Column("diagnostics", sa.Text(), nullable=False, server_default="[]"),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.UniqueConstraint("scan_id", "detection_id", name="uq_scan_detection"),
    )
    op.create_table(
        "project_inventories",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column(
            "scan_id",
            sa.String(length=64),
            sa.ForeignKey("project_scans.scan_id", ondelete="CASCADE"),
            nullable=False,
            unique=True,
        ),
        sa.Column(
            "project_id",
            sa.String(length=64),
            sa.ForeignKey("projects.project_id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column("payload", sa.Text(), nullable=False),
        sa.Column("content_fingerprint", sa.String(length=64), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_table(
        "project_capabilities",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column(
            "project_id",
            sa.String(length=64),
            sa.ForeignKey("projects.project_id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column("node_id", sa.String(length=128), nullable=False),
        sa.Column("node_type", sa.String(length=32), nullable=False),
        sa.Column("label", sa.String(length=255), nullable=False),
        sa.Column("evidence", sa.Text(), nullable=False, server_default=""),
        sa.Column("confidence", sa.Float(), nullable=False, server_default="0"),
        sa.Column("files", sa.Text(), nullable=False, server_default="[]"),
        sa.UniqueConstraint("project_id", "node_id", name="uq_project_capability"),
    )
    op.create_table(
        "project_capability_edges",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column(
            "project_id",
            sa.String(length=64),
            sa.ForeignKey("projects.project_id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column("edge_id", sa.String(length=128), nullable=False),
        sa.Column("edge_type", sa.String(length=32), nullable=False),
        sa.Column("from_node_id", sa.String(length=128), nullable=False),
        sa.Column("to_node_id", sa.String(length=128), nullable=False),
        sa.Column("evidence", sa.Text(), nullable=False, server_default=""),
        sa.Column("confidence", sa.Float(), nullable=False, server_default="0"),
        sa.Column("files", sa.Text(), nullable=False, server_default="[]"),
        sa.UniqueConstraint("project_id", "edge_id", name="uq_project_capability_edge"),
    )
    op.create_table(
        "profile_recommendations",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column(
            "scan_id",
            sa.String(length=64),
            sa.ForeignKey("project_scans.scan_id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column("profile_id", sa.String(length=128), nullable=False),
        sa.Column("profile_version", sa.String(length=32), nullable=False, server_default=""),
        sa.Column("recommendation", sa.String(length=32), nullable=False),
        sa.Column("confidence", sa.Float(), nullable=False, server_default="0"),
        sa.Column("evidence", sa.Text(), nullable=False, server_default=""),
        sa.Column("reason", sa.Text(), nullable=False, server_default=""),
        sa.Column("missing_evidence", sa.Text(), nullable=False, server_default="[]"),
        sa.Column("conflicting_evidence", sa.Text(), nullable=False, server_default="[]"),
        sa.UniqueConstraint("scan_id", "profile_id", name="uq_profile_recommendation"),
    )
    op.create_table(
        "project_profile_selections",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column(
            "project_id",
            sa.String(length=64),
            sa.ForeignKey("projects.project_id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column("profile_id", sa.String(length=128), nullable=False),
        sa.Column("source", sa.String(length=32), nullable=False, server_default="recommended"),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.UniqueConstraint(
            "project_id", "profile_id", name="uq_project_profile_selection"
        ),
    )

    # ---- validator tables ------------------------------------------------
    op.create_table(
        "audits",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("audit_id", sa.String(length=64), nullable=False, unique=True),
        sa.Column(
            "project_id",
            sa.String(length=64),
            sa.ForeignKey("projects.project_id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column("standard_release", sa.String(length=32), nullable=False),
        sa.Column("standard_snapshot", sa.String(length=64), nullable=False),
        sa.Column("standard_fingerprint", sa.String(length=64), nullable=False),
        sa.Column("profile_ids", sa.Text(), nullable=False, server_default="[]"),
        sa.Column("profile_versions", sa.Text(), nullable=False, server_default="{}"),
        sa.Column("started_at", sa.DateTime(), nullable=False),
        sa.Column("completed_at", sa.DateTime()),
        sa.Column("status", sa.String(length=16), nullable=False, server_default="COMPLETED"),
    )
    op.create_table(
        "audit_rule_applicability",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column(
            "audit_id",
            sa.String(length=64),
            sa.ForeignKey("audits.audit_id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column("rule_id", sa.String(length=64), nullable=False),
        sa.Column("rule_version", sa.String(length=32), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("reason", sa.Text(), nullable=False, server_default=""),
        sa.Column("profile_ids", sa.Text(), nullable=False, server_default="[]"),
        sa.Column("evidence", sa.Text(), nullable=False, server_default=""),
        sa.UniqueConstraint("audit_id", "rule_id", name="uq_audit_applicability"),
    )
    op.create_table(
        "validator_registry",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("validator_id", sa.String(length=64), nullable=False),
        sa.Column("version", sa.String(length=32), nullable=False),
        sa.Column("manifest", sa.Text(), nullable=False, server_default="{}"),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.UniqueConstraint("validator_id", "version", name="uq_validator_version"),
    )
    op.create_table(
        "validator_runs",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column(
            "audit_id",
            sa.String(length=64),
            sa.ForeignKey("audits.audit_id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column("validator_id", sa.String(length=64), nullable=False),
        sa.Column("validator_version", sa.String(length=32), nullable=False),
        sa.Column("rule_id", sa.String(length=64), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("duration_ms", sa.Float(), nullable=False, server_default="0"),
        sa.Column("diagnostics", sa.Text(), nullable=False, server_default="[]"),
        sa.UniqueConstraint(
            "audit_id", "validator_id", "rule_id", name="uq_validator_run"
        ),
    )
    op.create_table(
        "findings",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column(
            "audit_id",
            sa.String(length=64),
            sa.ForeignKey("audits.audit_id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column("finding_id", sa.String(length=64), nullable=False, unique=True),
        sa.Column("rule_id", sa.String(length=64), nullable=False),
        sa.Column("rule_version", sa.String(length=32), nullable=False),
        sa.Column("profile_ids", sa.Text(), nullable=False, server_default="[]"),
        sa.Column("validator_id", sa.String(length=64), nullable=False, server_default=""),
        sa.Column("validator_version", sa.String(length=32), nullable=False, server_default=""),
        sa.Column("status", sa.String(length=32), nullable=False, index=True),
        sa.Column("severity", sa.String(length=16), nullable=False),
        sa.Column("confidence", sa.Float(), nullable=False, server_default="0"),
        sa.Column("title", sa.Text(), nullable=False, server_default=""),
        sa.Column("message", sa.Text(), nullable=False, server_default=""),
        sa.Column("file", sa.Text(), nullable=False, server_default=""),
        sa.Column("start_line", sa.Integer()),
        sa.Column("end_line", sa.Integer()),
        sa.Column("start_column", sa.Integer()),
        sa.Column("end_column", sa.Integer()),
        sa.Column("evidence_hash", sa.String(length=64), nullable=False, server_default=""),
        sa.Column("risk", sa.Text(), nullable=False, server_default=""),
        sa.Column("remediation", sa.Text(), nullable=False, server_default=""),
        sa.Column("exception", sa.String(length=64), nullable=False, server_default=""),
        sa.Column("related_findings", sa.Text(), nullable=False, server_default="[]"),
        sa.Column("detected_at", sa.String(length=64), nullable=False),
        sa.UniqueConstraint("finding_id", name="uq_finding_id"),
    )
    op.create_table(
        "finding_evidence",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column(
            "audit_id",
            sa.String(length=64),
            sa.ForeignKey("audits.audit_id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column(
            "finding_id",
            sa.String(length=64),
            sa.ForeignKey("findings.finding_id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("evidence_id", sa.String(length=64), nullable=False),
        sa.Column("evidence_type", sa.String(length=32), nullable=False),
        sa.Column("file", sa.Text(), nullable=False, server_default=""),
        sa.Column("location", sa.Text(), nullable=False, server_default="{}"),
        sa.Column("excerpt", sa.Text(), nullable=False, server_default=""),
        sa.Column("normalized_value", sa.Text(), nullable=False, server_default=""),
        sa.Column("collector", sa.String(length=64), nullable=False, server_default=""),
        sa.Column("collector_version", sa.String(length=32), nullable=False, server_default=""),
        sa.Column("content_hash", sa.String(length=64), nullable=False),
        sa.Column("redaction", sa.Text(), nullable=False, server_default=""),
        sa.UniqueConstraint("finding_id", "evidence_id", name="uq_finding_evidence"),
    )
    op.create_table(
        "audit_scores",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column(
            "audit_id",
            sa.String(length=64),
            sa.ForeignKey("audits.audit_id", ondelete="CASCADE"),
            nullable=False,
            unique=True,
        ),
        sa.Column("payload", sa.Text(), nullable=False),
    )
    op.create_table(
        "audit_reports",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column(
            "audit_id",
            sa.String(length=64),
            sa.ForeignKey("audits.audit_id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column("format", sa.String(length=16), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.UniqueConstraint("audit_id", "format", name="uq_audit_report_format"),
    )
    op.create_table(
        "audit_comparisons",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("old_audit_id", sa.String(length=64), nullable=False),
        sa.Column("new_audit_id", sa.String(length=64), nullable=False),
        sa.Column("payload", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.UniqueConstraint("old_audit_id", "new_audit_id", name="uq_audit_comparison"),
    )
    op.create_table(
        "project_lock_snapshots",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column(
            "project_id",
            sa.String(length=64),
            sa.ForeignKey("projects.project_id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column("lock_hash", sa.String(length=64), nullable=False),
        sa.Column("lock_content", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.UniqueConstraint("project_id", "lock_hash", name="uq_project_lock_snapshot"),
    )
    op.create_table(
        "project_diagnostics",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column(
            "project_id",
            sa.String(length=64),
            sa.ForeignKey("projects.project_id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column("scan_id", sa.String(length=64), nullable=False, server_default=""),
        sa.Column("level", sa.String(length=16), nullable=False, server_default="WARN"),
        sa.Column("code", sa.String(length=64), nullable=False, server_default=""),
        sa.Column("message", sa.Text(), nullable=False, server_default=""),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )


def downgrade() -> None:
    for table in (
        "project_diagnostics",
        "project_lock_snapshots",
        "audit_comparisons",
        "audit_reports",
        "audit_scores",
        "finding_evidence",
        "findings",
        "validator_runs",
        "validator_registry",
        "audit_rule_applicability",
        "audits",
        "project_profile_selections",
        "profile_recommendations",
        "project_capability_edges",
        "project_capabilities",
        "project_inventories",
        "detections",
        "detector_registry",
        "project_file_fingerprints",
        "project_files",
        "project_scans",
        "project_instances",
        "projects",
    ):
        op.drop_table(table)
