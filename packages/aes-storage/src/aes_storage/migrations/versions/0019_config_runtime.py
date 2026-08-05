"""Add model-service connections, runtime resolution, fix-task linkage.

Revision ID: 0019
Revises: 0018
Create Date: 2026-08-05

S13 Configuration Clarity and Runtime Repair:

- provider_connections: a model-service connection is ONE instance of a
  provider adapter (deterministic | openai-compatible) bound to a profile
  preset, with its own base_url/model/secret_ref/status/enabled/is_default/
  purpose. Multiple connections per provider type coexist (the old
  model_provider_configurations row per provider_type stays as the legacy
  single-instance fallback).
- execution_profiles.provider_connection_id: an execution profile can pin the
  exact model-service connection it uses (AES_MANAGED); empty keeps the
  legacy provider_type resolution.
- task_test_results.resolved_command / python_path / env_source: the packaged
  test executor must persist the original command, the resolved command, the
  resolved interpreter path and where that interpreter came from.
- findings.task_id / fix_task_status: idempotent "approved findings -> repair
  task" linkage so the same finding never spawns multiple tasks.

Brand-neutral: no table/column references a specific host or provider.
"""

from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0019"
down_revision: Union[str, Sequence[str], None] = "0018"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "provider_connections",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("connection_id", sa.String(length=64), nullable=False, unique=True),
        sa.Column("name", sa.String(length=128), nullable=False),
        sa.Column("provider_type", sa.String(length=64), nullable=False, index=True),
        sa.Column("profile_id", sa.String(length=64), nullable=False, server_default=""),
        sa.Column("base_url", sa.Text(), nullable=False, server_default=""),
        sa.Column("model", sa.String(length=128), nullable=False, server_default=""),
        # Secret reference only (env:VAR / session:<id>); never a literal key.
        sa.Column("secret_ref", sa.String(length=128), nullable=False, server_default=""),
        sa.Column("request_timeout", sa.Integer(), nullable=False, server_default="30"),
        sa.Column("status", sa.String(length=16), nullable=False, server_default="UNCONFIGURED"),
        sa.Column("enabled", sa.Boolean(), nullable=False, server_default="1"),
        sa.Column("is_default", sa.Boolean(), nullable=False, server_default="0"),
        # Model-usage role: planning | review | coding | any
        sa.Column("purpose", sa.String(length=32), nullable=False, server_default="any"),
        sa.Column("last_test_result", sa.Text(), nullable=False, server_default="{}"),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.Column("payload", sa.Text(), nullable=False, server_default="{}"),
    )
    op.add_column(
        "execution_profiles",
        sa.Column("provider_connection_id", sa.String(length=64), nullable=False, server_default=""),
    )
    # Packaged test-executor evidence: original vs resolved command, interpreter
    # path and interpreter source.
    op.add_column(
        "task_test_results",
        sa.Column("resolved_command", sa.Text(), nullable=False, server_default=""),
    )
    op.add_column(
        "task_test_results",
        sa.Column("python_path", sa.Text(), nullable=False, server_default=""),
    )
    op.add_column(
        "task_test_results",
        sa.Column("env_source", sa.String(length=32), nullable=False, server_default=""),
    )
    # Idempotent approved-findings -> repair-task linkage.
    op.add_column(
        "findings",
        sa.Column("task_id", sa.String(length=64), nullable=True),
    )
    op.add_column(
        "findings",
        sa.Column("fix_task_status", sa.String(length=16), nullable=False, server_default=""),
    )
    op.create_index("ix_findings_task_id", "findings", ["task_id"])


def downgrade() -> None:
    op.drop_index("ix_findings_task_id", table_name="findings")
    op.drop_column("findings", "fix_task_status")
    op.drop_column("findings", "task_id")
    op.drop_column("task_test_results", "env_source")
    op.drop_column("task_test_results", "python_path")
    op.drop_column("task_test_results", "resolved_command")
    op.drop_column("execution_profiles", "provider_connection_id")
    op.drop_table("provider_connections")
