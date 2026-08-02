"""Create S3 Book Compiler tables.

Revision ID: 0003
Revises: 0002
Create Date: 2026-08-02
"""

from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0003"
down_revision: Union[str, Sequence[str], None] = "0002"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "compile_runs",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column(
            "source_id",
            sa.String(length=128),
            sa.ForeignKey("source_definitions.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "snapshot_id",
            sa.String(length=255),
            sa.ForeignKey("source_snapshots.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("compiler_version", sa.String(length=32), nullable=False),
        sa.Column("parser_version", sa.String(length=128), nullable=False),
        sa.Column("config_hash", sa.String(length=64), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("started_at", sa.DateTime(), nullable=False),
        sa.Column("completed_at", sa.DateTime()),
        sa.Column("input_hash", sa.String(length=64), nullable=False),
        sa.Column("output_hash", sa.String(length=64)),
        sa.Column("file_count", sa.Integer(), nullable=False),
        sa.Column("succeeded_file_count", sa.Integer(), nullable=False),
        sa.Column("failed_file_count", sa.Integer(), nullable=False),
        sa.Column("block_count", sa.Integer(), nullable=False),
        sa.Column("block_counts", sa.Text(), nullable=False),
        sa.Column("warnings", sa.Text(), nullable=False),
        sa.Column("errors", sa.Text(), nullable=False),
        sa.Column("usable", sa.Boolean(), nullable=False),
        sa.Column("incremental", sa.Boolean(), nullable=False),
        sa.Column("based_on_run_id", sa.String(length=64)),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.UniqueConstraint(
            "snapshot_id",
            "compiler_version",
            "config_hash",
            name="uq_compile_runs_snapshot_version_config",
        ),
    )
    op.create_table(
        "source_documents",
        sa.Column("id", sa.String(length=255), primary_key=True),
        sa.Column(
            "compile_run_id",
            sa.String(length=64),
            sa.ForeignKey("compile_runs.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "snapshot_id",
            sa.String(length=255),
            sa.ForeignKey("source_snapshots.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("file_path", sa.Text(), nullable=False),
        sa.Column("file_class", sa.String(length=32), nullable=False),
        sa.Column("file_type", sa.String(length=32), nullable=False),
        sa.Column("sha256", sa.String(length=64), nullable=False),
        sa.Column("size", sa.Integer(), nullable=False),
        sa.Column("line_count", sa.Integer(), nullable=False),
        sa.Column("block_count", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("document_order", sa.Integer(), nullable=False),
        sa.UniqueConstraint("compile_run_id", "file_path", name="uq_source_documents_run_path"),
    )
    op.create_table(
        "source_blocks",
        sa.Column("id", sa.String(length=255), primary_key=True),
        sa.Column(
            "compile_run_id",
            sa.String(length=64),
            sa.ForeignKey("compile_runs.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "snapshot_id",
            sa.String(length=255),
            sa.ForeignKey("source_snapshots.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("file_path", sa.Text(), nullable=False),
        sa.Column(
            "document_id",
            sa.String(length=255),
            sa.ForeignKey("source_documents.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("logical_block_id", sa.String(length=255), index=True),
        sa.Column("block_type", sa.String(length=64), nullable=False),
        sa.Column("ordinal", sa.Integer(), nullable=False),
        sa.Column("heading_path", sa.Text(), nullable=False),
        sa.Column(
            "parent_block_id",
            sa.String(length=255),
            sa.ForeignKey("source_blocks.id", ondelete="SET NULL"),
        ),
        sa.Column("previous_block_id", sa.String(length=255)),
        sa.Column("next_block_id", sa.String(length=255)),
        sa.Column("start_line", sa.Integer(), nullable=False),
        sa.Column("end_line", sa.Integer(), nullable=False),
        sa.Column("start_col", sa.Integer(), nullable=False),
        sa.Column("end_col", sa.Integer(), nullable=False),
        sa.Column("ast_path", sa.Text(), nullable=False),
        sa.Column("raw_content", sa.Text(), nullable=False),
        sa.Column("normalized_content", sa.Text(), nullable=False),
        sa.Column("raw_content_hash", sa.String(length=64), nullable=False),
        sa.Column("content_hash", sa.String(length=64), nullable=False),
        sa.Column("language", sa.String(length=64)),
        sa.Column("meta", sa.Text(), nullable=False),
        sa.UniqueConstraint(
            "compile_run_id",
            "document_id",
            "ordinal",
            name="uq_source_blocks_run_doc_ordinal",
        ),
    )
    op.create_table(
        "source_block_edges",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column(
            "compile_run_id",
            sa.String(length=64),
            sa.ForeignKey("compile_runs.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "snapshot_id",
            sa.String(length=255),
            sa.ForeignKey("source_snapshots.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "from_block_id",
            sa.String(length=255),
            sa.ForeignKey("source_blocks.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "to_block_id",
            sa.String(length=255),
            sa.ForeignKey("source_blocks.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("edge_type", sa.String(length=32), nullable=False),
        sa.UniqueConstraint(
            "from_block_id",
            "to_block_id",
            "edge_type",
            name="uq_block_edges_triple",
        ),
    )
    op.create_table(
        "source_block_annotations",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column(
            "compile_run_id",
            sa.String(length=64),
            sa.ForeignKey("compile_runs.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "block_id",
            sa.String(length=255),
            sa.ForeignKey("source_blocks.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column("annotation_type", sa.String(length=64), nullable=False),
        sa.Column("value", sa.Text(), nullable=False),
        sa.Column("line_no", sa.Integer()),
        sa.Column("meta", sa.Text(), nullable=False),
    )
    op.create_table(
        "source_resources",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column(
            "compile_run_id",
            sa.String(length=64),
            sa.ForeignKey("compile_runs.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "snapshot_id",
            sa.String(length=255),
            sa.ForeignKey("source_snapshots.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "referenced_by_block_id",
            sa.String(length=255),
            sa.ForeignKey("source_blocks.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column("resource_path", sa.Text(), nullable=False),
        sa.Column("kind", sa.String(length=64), nullable=False),
        sa.Column("target_type", sa.String(length=32), nullable=False),
        sa.Column("exists", sa.Boolean(), nullable=False),
        sa.Column("inside_snapshot", sa.Boolean(), nullable=False),
        sa.Column("is_remote", sa.Boolean(), nullable=False),
        sa.Column("referenced_raw", sa.Text(), nullable=False),
        sa.Column("meta", sa.Text(), nullable=False),
    )
    op.create_table(
        "compile_diagnostics",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column(
            "compile_run_id",
            sa.String(length=64),
            sa.ForeignKey("compile_runs.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column(
            "document_id",
            sa.String(length=255),
            sa.ForeignKey("source_documents.id", ondelete="SET NULL"),
        ),
        sa.Column(
            "block_id",
            sa.String(length=255),
            sa.ForeignKey("source_blocks.id", ondelete="SET NULL"),
        ),
        sa.Column("level", sa.String(length=32), nullable=False),
        sa.Column("code", sa.String(length=64), nullable=False),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column("line_no", sa.Integer()),
        sa.Column("meta", sa.Text(), nullable=False),
    )
    op.create_table(
        "block_identity_mappings",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column(
            "snapshot_id",
            sa.String(length=255),
            sa.ForeignKey("source_snapshots.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "block_id",
            sa.String(length=255),
            sa.ForeignKey("source_blocks.id", ondelete="CASCADE"),
        ),
        sa.Column("logical_block_id", sa.String(length=255), index=True),
        sa.Column("previous_snapshot_id", sa.String(length=255)),
        sa.Column("previous_block_id", sa.String(length=255)),
        sa.Column("match_kind", sa.String(length=32), nullable=False),
        sa.Column("content_hash", sa.String(length=64)),
        sa.UniqueConstraint("snapshot_id", "block_id", name="uq_block_identity_snapshot_block"),
    )


def downgrade() -> None:
    op.drop_table("block_identity_mappings")
    op.drop_table("compile_diagnostics")
    op.drop_table("source_resources")
    op.drop_table("source_block_annotations")
    op.drop_table("source_block_edges")
    op.drop_table("source_blocks")
    op.drop_table("source_documents")
    op.drop_table("compile_runs")
