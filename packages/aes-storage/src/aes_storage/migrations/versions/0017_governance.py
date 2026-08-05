"""Add task-level governance fields: acceptance criteria and max rounds.

Revision ID: 0017
Revises: 0016
Create Date: 2026-08-05

The supervisor loop needs per-task acceptance criteria (what must be true for
completion) and a maximum number of repair rounds. Both live on the task row so
they survive plan regeneration.

Brand-neutral: no host/provider/model references.
"""

from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0017"
down_revision: Union[str, Sequence[str], None] = "0016"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "tasks",
        sa.Column("acceptance_criteria", sa.Text(), nullable=False, server_default="[]"),
    )
    op.add_column(
        "tasks",
        sa.Column("max_rounds", sa.Integer(), nullable=False, server_default="3"),
    )


def downgrade() -> None:
    op.drop_column("tasks", "max_rounds")
    op.drop_column("tasks", "acceptance_criteria")
