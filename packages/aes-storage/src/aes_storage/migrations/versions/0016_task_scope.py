"""Add per-task file scope and test command (S13 Usability Repair).

Revision ID: 0016
Revises: 0015
Create Date: 2026-08-05

The task module lets the user choose which files may be modified and which
test command validates the change before a plan is generated. These defaults
are stored on the task row (the plan then carries the approved scope).

Brand-neutral: no host/provider/model references.
"""

from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0016"
down_revision: Union[str, Sequence[str], None] = "0015"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "tasks",
        sa.Column("files_allowed", sa.Text(), nullable=False, server_default="[]"),
    )
    op.add_column(
        "tasks",
        sa.Column("files_forbidden", sa.Text(), nullable=False, server_default="[]"),
    )
    op.add_column(
        "tasks",
        sa.Column("test_command", sa.Text(), nullable=False, server_default=""),
    )


def downgrade() -> None:
    op.drop_column("tasks", "test_command")
    op.drop_column("tasks", "files_forbidden")
    op.drop_column("tasks", "files_allowed")
