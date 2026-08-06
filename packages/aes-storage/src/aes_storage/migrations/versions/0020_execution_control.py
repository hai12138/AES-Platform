"""Execution control and observability: profile versioning + snapshots,
task lifecycle, finding attempts, onboarding, budget.

Revision ID: 0020
Revises: 0019
Create Date: 2026-08-06

S13 Execution Control and Observability Repair:

- execution_profiles.enabled/version/updated_at: profiles become editable with
  a version; a profile is enabled/disabled and edits bump the version.
- task_runs.profile_snapshot: the FULL execution-profile configuration is
  frozen when a run starts, so later edits never change running/historical
  tasks (new tasks use the new version).
- task_runs cancellation/void metadata: who/why/when.
- tasks.archived / tasks.voided: terminal lifecycle states (archive, void).
- provider_connections.allow_untested: an explicitly-allowed-untested real
  connection counts as configured for first-run onboarding.
- finding_task_attempts: full Finding -> Task attempt history (attempt 1
  failed/voided -> attempt 2 current). findings.task_id stays the CURRENT
  attempt; old evidence is never deleted.

Brand-neutral: no host/provider/model references.
"""

from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0020"
down_revision: Union[str, Sequence[str], None] = "0019"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # ---- execution profiles: editable + versioned + enabled ----------------
    op.add_column(
        "execution_profiles",
        sa.Column("enabled", sa.Boolean(), nullable=False, server_default="1"),
    )
    op.add_column(
        "execution_profiles",
        sa.Column("version", sa.Integer(), nullable=False, server_default="1"),
    )
    op.add_column(
        "execution_profiles",
        sa.Column("updated_at", sa.DateTime(), nullable=True),
    )

    # ---- task runs: frozen profile snapshot + lifecycle metadata ------------
    op.add_column(
        "task_runs",
        sa.Column("profile_snapshot", sa.Text(), nullable=False, server_default="{}"),
    )
    op.add_column(
        "task_runs",
        sa.Column("preflight", sa.Text(), nullable=False, server_default="[]"),
    )
    op.add_column(
        "task_runs",
        sa.Column("cancelled_reason", sa.Text(), nullable=False, server_default=""),
    )
    op.add_column(
        "task_runs",
        sa.Column("cancelled_by", sa.String(length=64), nullable=False, server_default=""),
    )
    op.add_column(
        "task_runs",
        sa.Column("voided", sa.Boolean(), nullable=False, server_default="0"),
    )
    op.add_column(
        "task_runs",
        sa.Column("void_reason", sa.Text(), nullable=False, server_default=""),
    )
    op.add_column(
        "task_runs",
        sa.Column("voided_by", sa.String(length=64), nullable=False, server_default=""),
    )
    op.add_column(
        "task_runs",
        sa.Column("voided_at", sa.DateTime(), nullable=True),
    )

    # ---- tasks: archive / void lifecycle ------------------------------------
    op.add_column(
        "tasks",
        sa.Column("archived", sa.Boolean(), nullable=False, server_default="0"),
    )
    op.add_column(
        "tasks",
        sa.Column("voided", sa.Boolean(), nullable=False, server_default="0"),
    )
    op.add_column(
        "tasks",
        sa.Column("void_reason", sa.Text(), nullable=False, server_default=""),
    )
    op.add_column(
        "tasks",
        sa.Column("parent_task_id", sa.String(length=64), nullable=False, server_default=""),
    )

    # ---- provider connections: explicit "allowed untested" -----------------
    op.add_column(
        "provider_connections",
        sa.Column("allow_untested", sa.Boolean(), nullable=False, server_default="0"),
    )

    # ---- Finding -> Task attempt history ------------------------------------
    op.create_table(
        "finding_task_attempts",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column(
            "finding_id",
            sa.String(length=64),
            sa.ForeignKey("findings.finding_id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column("audit_id", sa.String(length=64), nullable=False, index=True),
        sa.Column("task_id", sa.String(length=64), nullable=False),
        sa.Column("attempt_no", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="CREATED"),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("finding_task_attempts")
    op.drop_column("provider_connections", "allow_untested")
    op.drop_column("tasks", "parent_task_id")
    op.drop_column("tasks", "void_reason")
    op.drop_column("tasks", "voided")
    op.drop_column("tasks", "archived")
    op.drop_column("task_runs", "voided_at")
    op.drop_column("task_runs", "voided_by")
    op.drop_column("task_runs", "void_reason")
    op.drop_column("task_runs", "voided")
    op.drop_column("task_runs", "cancelled_by")
    op.drop_column("task_runs", "cancelled_reason")
    op.drop_column("task_runs", "preflight")
    op.drop_column("task_runs", "profile_snapshot")
    op.drop_column("execution_profiles", "updated_at")
    op.drop_column("execution_profiles", "version")
    op.drop_column("execution_profiles", "enabled")
