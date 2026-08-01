"""Create S1 base tables: storage_metadata, system_config.

Revision ID: 0001
Revises:
Create Date: 2026-08-01
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

from aes_core.versioning import AES_LAB_VERSION, STORAGE_SCHEMA_VERSION

revision: str = "0001"
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def upgrade() -> None:
    op.create_table(
        "storage_metadata",
        sa.Column("key", sa.String(length=128), primary_key=True),
        sa.Column("value", sa.Text(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
    )
    op.create_table(
        "system_config",
        sa.Column("key", sa.String(length=255), primary_key=True),
        sa.Column("value", sa.Text(), nullable=False),
        sa.Column("scope", sa.String(length=32), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
    )
    bind = op.get_bind()
    now = _utcnow()
    bind.execute(
        sa.text(
            "INSERT INTO storage_metadata (key, value, updated_at) "
            "VALUES (:k, :v, :t)"
        ),
        [
            {"k": "schema_version", "v": str(STORAGE_SCHEMA_VERSION), "t": now},
            {"k": "aes_version", "v": AES_LAB_VERSION, "t": now},
        ],
    )


def downgrade() -> None:
    op.drop_table("system_config")
    op.drop_table("storage_metadata")
