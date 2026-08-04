"""Create S13 E2 tables: project root path and finding reviews.

Revision ID: 0014
Revises: 0013
Create Date: 2026-08-04
"""

from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0014"
down_revision: Union[str, Sequence[str], None] = "0013"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Store the full absolute project path so the Web UI can re-run audits on
    # an imported project (the legacy root_ref column only holds the dir name).
    op.add_column(
        "projects",
        sa.Column("root_path", sa.Text(), nullable=False, server_default=""),
    )
    # Review decisions for audit findings (E2). The audit itself stays
    # immutable; this is a separate, idempotent per-finding decision layer.
    op.create_table(
        "finding_reviews",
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
        sa.Column("decision", sa.String(length=16), nullable=False),
        sa.Column("note", sa.Text(), nullable=False, server_default=""),
        sa.Column("reviewed_at", sa.DateTime(), nullable=False),
        sa.UniqueConstraint("audit_id", "finding_id", name="uq_finding_review"),
    )


def downgrade() -> None:
    op.drop_table("finding_reviews")
    op.drop_column("projects", "root_path")
