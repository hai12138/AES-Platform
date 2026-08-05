"""Add full test-execution evidence to task test results.

Revision ID: 0018
Revises: 0017
Create Date: 2026-08-05

AES's independent test executor must persist everything needed to prove that
AES — not the Coding Agent — verified the deliverable:

- working_directory: where the command actually ran
- tree_ref: the git baseline/tree the command ran against
- timed_out: whether the command exceeded the timeout
- snapshot: post-run SHA-256 hash map of the working tree (workspace snapshot)
- kind: "primary" = the task's test command; "evidence" = per-criterion
  evidence commands bound to acceptance criteria

Brand-neutral: no host/provider/model references.
"""

from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0018"
down_revision: Union[str, Sequence[str], None] = "0017"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "task_test_results",
        sa.Column("working_directory", sa.Text(), nullable=False, server_default=""),
    )
    op.add_column(
        "task_test_results",
        sa.Column("tree_ref", sa.String(64), nullable=False, server_default=""),
    )
    op.add_column(
        "task_test_results",
        sa.Column("timed_out", sa.Boolean(), nullable=False, server_default="0"),
    )
    op.add_column(
        "task_test_results",
        sa.Column("snapshot", sa.Text(), nullable=False, server_default="{}"),
    )
    op.add_column(
        "task_test_results",
        sa.Column("kind", sa.String(16), nullable=False, server_default="primary"),
    )


def downgrade() -> None:
    op.drop_column("task_test_results", "kind")
    op.drop_column("task_test_results", "snapshot")
    op.drop_column("task_test_results", "timed_out")
    op.drop_column("task_test_results", "tree_ref")
    op.drop_column("task_test_results", "working_directory")
