"""Create S11 MCP server and host adapter tables.

Revision ID: 0011
Revises: 0010
Create Date: 2026-08-02
"""

from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0011"
down_revision: Union[str, Sequence[str], None] = "0010"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


MCP_TABLES = [
    "mcp_server_versions",
    "mcp_protocol_capabilities",
    "mcp_tool_registry",
    "mcp_resource_registry",
    "mcp_prompt_registry",
    "mcp_invocations",
    "mcp_operation_handles",
    "mcp_authorization_decisions",
    "mcp_diagnostics",
]

HOST_TABLES = [
    "host_products",
    "host_surfaces",
    "host_installations",
    "host_detection_runs",
    "host_capability_snapshots",
    "adapter_registry",
    "adapter_versions",
    "host_artifact_builds",
    "host_artifacts",
    "host_artifact_files",
    "integration_plans",
    "integration_approvals",
    "installed_integrations",
    "integration_files",
    "integration_managed_blocks",
    "integration_verification_runs",
    "integration_verification_results",
    "integration_backups",
    "integration_conflicts",
    "integration_upgrades",
    "integration_uninstalls",
    "host_eval_runs",
    "host_eval_results",
]


def upgrade() -> None:
    # ---- MCP server tables ----------------------------------------------
    op.create_table(
        "mcp_server_versions",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("server_version", sa.String(length=32), nullable=False),
        sa.Column("sdk_version", sa.String(length=32), nullable=False),
        sa.Column("protocol_versions", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_table(
        "mcp_protocol_capabilities",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("protocol_version", sa.String(length=32), nullable=False),
        sa.Column("capability_id", sa.String(length=64), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("notes", sa.Text(), nullable=False, server_default=""),
        sa.UniqueConstraint("protocol_version", "capability_id", name="uq_mcp_protocol_capability"),
    )
    op.create_table(
        "mcp_tool_registry",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("tool_id", sa.String(length=64), nullable=False),
        sa.Column("version", sa.String(length=32), nullable=False),
        sa.Column("title", sa.String(length=255), nullable=False, server_default=""),
        sa.Column("description", sa.Text(), nullable=False, server_default=""),
        sa.Column("permission_class", sa.String(length=32), nullable=False),
        sa.Column("input_schema", sa.Text(), nullable=False, server_default="{}"),
        sa.Column("path_scope", sa.String(length=64), nullable=False, server_default="none"),
        sa.Column("network_scope", sa.String(length=64), nullable=False, server_default="none"),
        sa.Column("approval_policy", sa.String(length=32), nullable=False, server_default="auto"),
        sa.Column("enabled", sa.Boolean(), nullable=False, server_default="1"),
        sa.UniqueConstraint("tool_id", "version", name="uq_mcp_tool_version"),
    )
    op.create_table(
        "mcp_resource_registry",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("uri", sa.String(length=255), nullable=False, unique=True),
        sa.Column("name", sa.String(length=128), nullable=False),
        sa.Column("mime_type", sa.String(length=64), nullable=False, server_default="application/json"),
        sa.Column("versioned", sa.Boolean(), nullable=False, server_default="1"),
    )
    op.create_table(
        "mcp_prompt_registry",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("prompt_id", sa.String(length=64), nullable=False, unique=True),
        sa.Column("title", sa.String(length=255), nullable=False, server_default=""),
        sa.Column("description", sa.Text(), nullable=False, server_default=""),
        sa.Column("workflow_ref", sa.String(length=64), nullable=False, server_default=""),
        sa.Column("arguments", sa.Text(), nullable=False, server_default="{}"),
    )
    op.create_table(
        "mcp_invocations",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("request_id", sa.String(length=64), nullable=False, unique=True),
        sa.Column("trace_id", sa.String(length=64), nullable=False, index=True),
        sa.Column("host", sa.String(length=64), nullable=False, server_default=""),
        sa.Column("adapter", sa.String(length=64), nullable=False, server_default=""),
        sa.Column("tool_id", sa.String(length=64), nullable=False, index=True),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("permission_decision", sa.String(length=32), nullable=False, server_default=""),
        sa.Column("protocol_version", sa.String(length=32), nullable=False, server_default=""),
        sa.Column("elapsed_ms", sa.Float(), nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_table(
        "mcp_operation_handles",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("handle_id", sa.String(length=64), nullable=False, unique=True),
        sa.Column("handle_type", sa.String(length=64), nullable=False),
        sa.Column("created_by", sa.String(length=64), nullable=False),
        sa.Column("scope", sa.Text(), nullable=False, server_default="[]"),
        sa.Column("expires_at", sa.Float(), nullable=False),
        sa.Column("payload", sa.Text(), nullable=False, server_default="{}"),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_table(
        "mcp_authorization_decisions",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column(
            "invocation_id",
            sa.String(length=64),
            sa.ForeignKey("mcp_invocations.request_id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column("tool_id", sa.String(length=64), nullable=False),
        sa.Column("decision", sa.String(length=32), nullable=False),
        sa.Column("reason", sa.Text(), nullable=False, server_default=""),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_table(
        "mcp_diagnostics",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("trace_id", sa.String(length=64), nullable=False, index=True),
        sa.Column("diagnostic_type", sa.String(length=32), nullable=False),
        sa.Column("message", sa.Text(), nullable=False, server_default=""),
        sa.Column("payload", sa.Text(), nullable=False, server_default="{}"),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )

    # ---- host / adapter tables -------------------------------------------
    op.create_table(
        "host_products",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("host_id", sa.String(length=64), nullable=False, unique=True),
        sa.Column("display_name", sa.String(length=128), nullable=False),
        sa.Column("version_range", sa.String(length=64), nullable=False, server_default=""),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_table(
        "host_surfaces",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column(
            "host_id",
            sa.String(length=64),
            sa.ForeignKey("host_products.host_id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column("surface_id", sa.String(length=64), nullable=False),
        sa.Column("label", sa.String(length=128), nullable=False, server_default=""),
        sa.Column("capabilities", sa.Text(), nullable=False, server_default="{}"),
        sa.UniqueConstraint("host_id", "surface_id", name="uq_host_surface"),
    )
    op.create_table(
        "host_installations",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column(
            "host_id",
            sa.String(length=64),
            sa.ForeignKey("host_products.host_id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column("surface_id", sa.String(length=64), nullable=False),
        sa.Column("detected_version", sa.String(length=64), nullable=False, server_default=""),
        sa.Column("installation_path", sa.Text(), nullable=False, server_default=""),
        sa.Column("detected_at", sa.DateTime(), nullable=False),
    )
    op.create_table(
        "host_detection_runs",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("run_id", sa.String(length=64), nullable=False, unique=True),
        sa.Column("allow_real", sa.Boolean(), nullable=False, server_default="0"),
        sa.Column("payload", sa.Text(), nullable=False, server_default="{}"),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_table(
        "host_capability_snapshots",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("snapshot_id", sa.String(length=64), nullable=False),
        sa.Column("host_id", sa.String(length=64), nullable=False, index=True),
        sa.Column("surface_id", sa.String(length=64), nullable=False),
        sa.Column("snapshot_version", sa.String(length=32), nullable=False, server_default="1"),
        sa.Column("detected_version", sa.String(length=64), nullable=False, server_default=""),
        sa.Column("detection_method", sa.String(length=32), nullable=False, server_default="STATIC_REGISTRY"),
        sa.Column("capabilities", sa.Text(), nullable=False, server_default="{}"),
        sa.Column("confidence", sa.String(length=16), nullable=False, server_default="LOW"),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.UniqueConstraint(
            "host_id", "surface_id", "snapshot_version", name="uq_host_capability_snapshot"
        ),
    )
    op.create_table(
        "adapter_registry",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("adapter_id", sa.String(length=64), nullable=False, unique=True),
        sa.Column("host_product", sa.String(length=64), nullable=False),
        sa.Column("supported_surfaces", sa.Text(), nullable=False, server_default="[]"),
        sa.Column("current_version", sa.String(length=32), nullable=False),
        sa.Column("enabled", sa.Boolean(), nullable=False, server_default="1"),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_table(
        "adapter_versions",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column(
            "adapter_id",
            sa.String(length=64),
            sa.ForeignKey("adapter_registry.adapter_id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column("version", sa.String(length=32), nullable=False),
        sa.Column("payload", sa.Text(), nullable=False, server_default="{}"),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.UniqueConstraint("adapter_id", "version", name="uq_adapter_version"),
    )
    op.create_table(
        "host_artifact_builds",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("build_id", sa.String(length=64), nullable=False, unique=True),
        sa.Column("adapter_id", sa.String(length=64), nullable=False, index=True),
        sa.Column("canonical_skill_release", sa.String(length=64), nullable=False),
        sa.Column("compiler_version", sa.String(length=32), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False, server_default="COMPLETED"),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_table(
        "host_artifacts",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("host_artifact_id", sa.String(length=64), nullable=False, unique=True),
        sa.Column("adapter_id", sa.String(length=64), nullable=False, index=True),
        sa.Column("adapter_version", sa.String(length=32), nullable=False),
        sa.Column("host_product", sa.String(length=64), nullable=False),
        sa.Column("host_surface", sa.String(length=64), nullable=False),
        sa.Column("host_version", sa.String(length=64), nullable=False, server_default=""),
        sa.Column("canonical_skill_release", sa.String(length=64), nullable=False),
        sa.Column("artifact_hash", sa.String(length=64), nullable=False),
        sa.Column("payload", sa.Text(), nullable=False, server_default="{}"),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.UniqueConstraint("adapter_id", "artifact_hash", name="uq_host_artifact_hash"),
    )
    op.create_table(
        "host_artifact_files",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column(
            "artifact_id",
            sa.String(length=64),
            sa.ForeignKey("host_artifacts.host_artifact_id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column("relative_path", sa.String(length=255), nullable=False),
        sa.Column("sha256", sa.String(length=64), nullable=False),
        sa.Column("size", sa.Integer(), nullable=False, server_default="0"),
    )
    op.create_table(
        "integration_plans",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("plan_id", sa.String(length=64), nullable=False, unique=True),
        sa.Column("host_installation", sa.String(length=64), nullable=False),
        sa.Column("host_surface", sa.String(length=64), nullable=False),
        sa.Column("scope", sa.String(length=16), nullable=False),
        sa.Column("adapter_id", sa.String(length=64), nullable=False),
        sa.Column("payload", sa.Text(), nullable=False),
        sa.Column("immutable", sa.Boolean(), nullable=False, server_default="1"),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_table(
        "integration_approvals",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("approval_id", sa.String(length=64), nullable=False, unique=True),
        sa.Column(
            "plan_id",
            sa.String(length=64),
            sa.ForeignKey("integration_plans.plan_id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column("scope", sa.String(length=16), nullable=False),
        sa.Column("decision", sa.String(length=16), nullable=False, server_default="PENDING"),
        sa.Column("reason", sa.Text(), nullable=False, server_default=""),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_table(
        "installed_integrations",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("integration_id", sa.String(length=64), nullable=False, unique=True),
        sa.Column("host_product", sa.String(length=64), nullable=False),
        sa.Column("host_surface", sa.String(length=64), nullable=False),
        sa.Column("host_version", sa.String(length=64), nullable=False, server_default=""),
        sa.Column("adapter_id", sa.String(length=64), nullable=False),
        sa.Column("adapter_version", sa.String(length=32), nullable=False),
        sa.Column("scope", sa.String(length=16), nullable=False),
        sa.Column("canonical_skill_release", sa.String(length=64), nullable=False, server_default=""),
        sa.Column("host_artifact_id", sa.String(length=64), nullable=False, server_default=""),
        sa.Column(
            "plan_id",
            sa.String(length=64),
            sa.ForeignKey("integration_plans.plan_id", ondelete="SET NULL"),
            nullable=True,
            index=True,
        ),
        sa.Column("mcp_server_version", sa.String(length=32), nullable=False, server_default=""),
        sa.Column("mcp_protocol_versions", sa.Text(), nullable=False, server_default="[]"),
        sa.Column("configuration_hashes", sa.Text(), nullable=False, server_default="{}"),
        sa.Column("backup_refs", sa.Text(), nullable=False, server_default="[]"),
        sa.Column("capability_mapping", sa.Text(), nullable=False, server_default="{}"),
        sa.Column("approved_operations", sa.Text(), nullable=False, server_default="[]"),
        sa.Column("installed_at", sa.DateTime(), nullable=False),
        sa.Column("verified_at", sa.DateTime()),
        sa.Column("verification_result", sa.String(length=16), nullable=False, server_default="PENDING"),
    )
    op.create_table(
        "integration_files",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column(
            "integration_id",
            sa.String(length=64),
            sa.ForeignKey("installed_integrations.integration_id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column("path", sa.Text(), nullable=False),
        sa.Column("sha256", sa.String(length=64), nullable=False),
        sa.Column("kind", sa.String(length=16), nullable=False, server_default="create"),
    )
    op.create_table(
        "integration_managed_blocks",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column(
            "integration_id",
            sa.String(length=64),
            sa.ForeignKey("installed_integrations.integration_id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column("path", sa.Text(), nullable=False),
        sa.Column("block_id", sa.String(length=64), nullable=False),
        sa.Column("block_hash", sa.String(length=64), nullable=False),
    )
    op.create_table(
        "integration_verification_runs",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("verification_id", sa.String(length=64), nullable=False, unique=True),
        sa.Column(
            "integration_id",
            sa.String(length=64),
            sa.ForeignKey("installed_integrations.integration_id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column("overall", sa.String(length=16), nullable=False),
        sa.Column("real_host", sa.Boolean(), nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_table(
        "integration_verification_results",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column(
            "verification_id",
            sa.String(length=64),
            sa.ForeignKey("integration_verification_runs.verification_id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column("check_id", sa.String(length=64), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("message", sa.Text(), nullable=False, server_default=""),
    )
    op.create_table(
        "integration_backups",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("backup_id", sa.String(length=64), nullable=False, unique=True),
        sa.Column(
            "integration_id",
            sa.String(length=64),
            sa.ForeignKey("installed_integrations.integration_id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column("backup_dir", sa.Text(), nullable=False),
        sa.Column("entries", sa.Text(), nullable=False, server_default="[]"),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_table(
        "integration_conflicts",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column(
            "plan_id",
            sa.String(length=64),
            sa.ForeignKey("integration_plans.plan_id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column("conflict_type", sa.String(length=64), nullable=False),
        sa.Column("path", sa.Text(), nullable=False, server_default=""),
        sa.Column("resolution", sa.String(length=32), nullable=False, server_default="USER_DECISION"),
        sa.Column("message", sa.Text(), nullable=False, server_default=""),
    )
    op.create_table(
        "integration_upgrades",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("upgrade_id", sa.String(length=64), nullable=False, unique=True),
        sa.Column(
            "integration_id",
            sa.String(length=64),
            sa.ForeignKey("installed_integrations.integration_id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column("from_version", sa.String(length=32), nullable=False),
        sa.Column("to_version", sa.String(length=32), nullable=False),
        sa.Column("payload", sa.Text(), nullable=False, server_default="{}"),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_table(
        "integration_uninstalls",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("uninstall_id", sa.String(length=64), nullable=False, unique=True),
        sa.Column(
            "integration_id",
            sa.String(length=64),
            sa.ForeignKey("installed_integrations.integration_id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column("removed_files", sa.Text(), nullable=False, server_default="[]"),
        sa.Column("removed_blocks", sa.Text(), nullable=False, server_default="[]"),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_table(
        "host_eval_runs",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("eval_run_id", sa.String(length=64), nullable=False, unique=True),
        sa.Column("host_id", sa.String(length=64), nullable=False, index=True),
        sa.Column("surface_id", sa.String(length=64), nullable=False),
        sa.Column("eval_type", sa.String(length=32), nullable=False, server_default="ADAPTER_FIXTURE"),
        sa.Column("payload", sa.Text(), nullable=False, server_default="{}"),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_table(
        "host_eval_results",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column(
            "eval_run_id",
            sa.String(length=64),
            sa.ForeignKey("host_eval_runs.eval_run_id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column("metric_id", sa.String(length=64), nullable=False),
        sa.Column("value", sa.Float(), nullable=False, server_default="0"),
        sa.Column("baseline", sa.Float()),
        sa.Column("detail", sa.Text(), nullable=False, server_default="{}"),
    )


def downgrade() -> None:
    for table in reversed(HOST_TABLES + MCP_TABLES):
        op.drop_table(table)
