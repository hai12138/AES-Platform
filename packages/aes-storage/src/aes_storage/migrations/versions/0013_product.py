"""Create S13 product runtime tables.

Revision ID: 0013
Revises: 0012
Create Date: 2026-08-03
"""

from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0013"
down_revision: Union[str, Sequence[str], None] = "0012"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "product_installations",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("installation_id", sa.String(length=64), nullable=False, unique=True),
        sa.Column("product_version", sa.String(length=32), nullable=False),
        sa.Column("platform", sa.String(length=32), nullable=False),
        sa.Column("architecture", sa.String(length=32), nullable=False),
        sa.Column("install_mode", sa.String(length=16), nullable=False),
        sa.Column("install_path", sa.Text(), nullable=False),
        sa.Column("data_path", sa.Text(), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False, server_default="PENDING"),
        sa.Column("payload", sa.Text(), nullable=False, server_default="{}"),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_table(
        "product_runtime_instances",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("instance_id", sa.String(length=64), nullable=False, unique=True),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("pid", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("api_port", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("payload", sa.Text(), nullable=False, server_default="{}"),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_table(
        "product_setup_runs",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("setup_run_id", sa.String(length=64), nullable=False, unique=True),
        sa.Column("mode", sa.String(length=16), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("payload", sa.Text(), nullable=False, server_default="{}"),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_table(
        "product_health_checks",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("health_check_id", sa.String(length=64), nullable=False, unique=True),
        sa.Column("overall", sa.String(length=16), nullable=False),
        sa.Column("payload", sa.Text(), nullable=False, server_default="{}"),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_table(
        "product_operations",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("operation_id", sa.String(length=64), nullable=False, unique=True),
        sa.Column("operation_type", sa.String(length=64), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("progress", sa.Float(), nullable=False, server_default="0"),
        sa.Column("payload", sa.Text(), nullable=False, server_default="{}"),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
    )
    op.create_table(
        "product_operation_events",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column(
            "operation_id",
            sa.String(length=64),
            sa.ForeignKey("product_operations.operation_id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column("event_type", sa.String(length=32), nullable=False),
        sa.Column("payload", sa.Text(), nullable=False, server_default="{}"),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_table(
        "product_settings",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("key", sa.String(length=128), nullable=False, unique=True),
        sa.Column("value", sa.Text(), nullable=False, server_default=""),
        sa.Column("source", sa.String(length=16), nullable=False, server_default="DEFAULT"),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
    )
    op.create_table(
        "secret_references",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("ref", sa.String(length=64), nullable=False, unique=True),
        sa.Column("backend", sa.String(length=32), nullable=False),
        sa.Column("key", sa.String(length=128), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_table(
        "backup_plans",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("backup_plan_id", sa.String(length=64), nullable=False, unique=True),
        sa.Column("scope", sa.String(length=32), nullable=False),
        sa.Column("payload", sa.Text(), nullable=False, server_default="{}"),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_table(
        "backup_records",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("backup_id", sa.String(length=64), nullable=False, unique=True),
        sa.Column("product_version", sa.String(length=32), nullable=False),
        sa.Column("schema_version", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("payload", sa.Text(), nullable=False, server_default="{}"),
        sa.Column("immutable", sa.Boolean(), nullable=False, server_default="1"),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_table(
        "backup_files",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column(
            "backup_id",
            sa.String(length=64),
            sa.ForeignKey("backup_records.backup_id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("sha256", sa.String(length=64), nullable=False),
        sa.Column("size", sa.Integer(), nullable=False, server_default="0"),
    )
    op.create_table(
        "restore_plans",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("restore_plan_id", sa.String(length=64), nullable=False, unique=True),
        sa.Column("backup_id", sa.String(length=64), nullable=False),
        sa.Column("payload", sa.Text(), nullable=False, server_default="{}"),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_table(
        "restore_runs",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("restore_id", sa.String(length=64), nullable=False, unique=True),
        sa.Column("backup_id", sa.String(length=64), nullable=False, index=True),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("payload", sa.Text(), nullable=False, server_default="{}"),
        sa.Column("immutable", sa.Boolean(), nullable=False, server_default="1"),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_table(
        "release_manifests",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("release_id", sa.String(length=64), nullable=False, unique=True),
        sa.Column("version", sa.String(length=32), nullable=False),
        sa.Column("channel", sa.String(length=32), nullable=False),
        sa.Column("commit", sa.String(length=64), nullable=False),
        sa.Column("payload", sa.Text(), nullable=False),
        sa.Column("immutable", sa.Boolean(), nullable=False, server_default="1"),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_table(
        "release_artifacts",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column(
            "release_id",
            sa.String(length=64),
            sa.ForeignKey("release_manifests.release_id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("sha256", sa.String(length=64), nullable=False),
        sa.Column("size", sa.Integer(), nullable=False, server_default="0"),
    )
    op.create_table(
        "release_signatures",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column(
            "release_id",
            sa.String(length=64),
            sa.ForeignKey("release_manifests.release_id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column("signature_type", sa.String(length=32), nullable=False),
        sa.Column("signature", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_table(
        "compatibility_manifests",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("compatibility_id", sa.String(length=64), nullable=False, unique=True),
        sa.Column("product_version", sa.String(length=32), nullable=False),
        sa.Column("payload", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_table(
        "update_channels",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("channel", sa.String(length=32), nullable=False, unique=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_table(
        "update_checks",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("check_id", sa.String(length=64), nullable=False, unique=True),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("payload", sa.Text(), nullable=False, server_default="{}"),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_table(
        "update_plans",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("update_plan_id", sa.String(length=64), nullable=False, unique=True),
        sa.Column("current_version", sa.String(length=32), nullable=False),
        sa.Column("target_version", sa.String(length=32), nullable=False),
        sa.Column("payload", sa.Text(), nullable=False),
        sa.Column("immutable", sa.Boolean(), nullable=False, server_default="1"),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_table(
        "update_downloads",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("download_id", sa.String(length=64), nullable=False, unique=True),
        sa.Column("release_id", sa.String(length=64), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("payload", sa.Text(), nullable=False, server_default="{}"),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_table(
        "update_runs",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("update_run_id", sa.String(length=64), nullable=False, unique=True),
        sa.Column(
            "update_plan_id",
            sa.String(length=64),
            sa.ForeignKey("update_plans.update_plan_id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("payload", sa.Text(), nullable=False, server_default="{}"),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_table(
        "update_rollbacks",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("update_rollback_id", sa.String(length=64), nullable=False, unique=True),
        sa.Column("backup_id", sa.String(length=64), nullable=False, server_default=""),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("payload", sa.Text(), nullable=False, server_default="{}"),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_table(
        "installation_manifests",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("installation_id", sa.String(length=64), nullable=False, unique=True),
        sa.Column("product_version", sa.String(length=32), nullable=False),
        sa.Column("platform", sa.String(length=32), nullable=False),
        sa.Column("architecture", sa.String(length=32), nullable=False),
        sa.Column("payload", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_table(
        "uninstall_runs",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("uninstall_run_id", sa.String(length=64), nullable=False, unique=True),
        sa.Column("mode", sa.String(length=32), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("payload", sa.Text(), nullable=False, server_default="{}"),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_table(
        "support_bundles",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("bundle_id", sa.String(length=64), nullable=False, unique=True),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("payload", sa.Text(), nullable=False, server_default="{}"),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_table(
        "product_diagnostics",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("diagnostic_id", sa.String(length=64), nullable=False, unique=True),
        sa.Column("overall", sa.String(length=16), nullable=False),
        sa.Column("payload", sa.Text(), nullable=False, server_default="{}"),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_table(
        "web_sessions",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("token_hash", sa.String(length=64), nullable=False),
        sa.Column("expires_at", sa.DateTime(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.UniqueConstraint("token_hash", name="uq_web_session_token"),
    )
    op.create_table(
        "security_events",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("event_id", sa.String(length=64), nullable=False, unique=True),
        sa.Column("event_type", sa.String(length=64), nullable=False),
        sa.Column("severity", sa.String(length=16), nullable=False),
        sa.Column("payload", sa.Text(), nullable=False, server_default="{}"),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )


def downgrade() -> None:
    for table in reversed(
        [
            "security_events",
            "web_sessions",
            "product_diagnostics",
            "support_bundles",
            "uninstall_runs",
            "installation_manifests",
            "update_rollbacks",
            "update_runs",
            "update_downloads",
            "update_plans",
            "update_checks",
            "update_channels",
            "compatibility_manifests",
            "release_signatures",
            "release_artifacts",
            "release_manifests",
            "restore_runs",
            "restore_plans",
            "backup_files",
            "backup_records",
            "backup_plans",
            "secret_references",
            "product_settings",
            "product_operation_events",
            "product_operations",
            "product_health_checks",
            "product_setup_runs",
            "product_runtime_instances",
            "product_installations",
        ]
    ):
        op.drop_table(table)
