"""Create S2 source governance tables (source mirror).

Revision ID: 0002
Revises: 0001
Create Date: 2026-08-02
"""

from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0002"
down_revision: Union[str, Sequence[str], None] = "0001"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "source_definitions",
        sa.Column("id", sa.String(length=128), primary_key=True),
        sa.Column("kind", sa.String(length=32), nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("repository_url", sa.Text(), nullable=False),
        sa.Column("default_branch", sa.String(length=255), nullable=False),
        sa.Column("pinned_branch", sa.String(length=255)),
        sa.Column("pinned_commit", sa.String(length=40)),
        sa.Column("canonical_language", sa.String(length=32), nullable=False),
        sa.Column("canonical_path", sa.String(length=255), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("config", sa.Text(), nullable=False),
        sa.Column("last_error", sa.Text()),
        sa.Column("discovered_at", sa.DateTime(), nullable=False),
        sa.Column("configured_at", sa.DateTime()),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
    )
    op.create_table(
        "source_snapshots",
        sa.Column("id", sa.String(length=255), primary_key=True),
        sa.Column(
            "source_id",
            sa.String(length=128),
            sa.ForeignKey("source_definitions.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("commit_sha", sa.String(length=40), nullable=False),
        sa.Column("branch", sa.String(length=255), nullable=False),
        sa.Column("repository_url", sa.Text(), nullable=False),
        sa.Column("sync_time", sa.DateTime(), nullable=False),
        sa.Column("canonical_language", sa.String(length=32), nullable=False),
        sa.Column("canonical_path", sa.String(length=255), nullable=False),
        sa.Column("license_id", sa.String(length=128)),
        sa.Column("license_review_required", sa.Boolean(), nullable=False),
        sa.Column("file_count", sa.Integer(), nullable=False),
        sa.Column("chapter_count", sa.Integer(), nullable=False),
        sa.Column("experiment_count", sa.Integer(), nullable=False),
        sa.Column("external_repository_count", sa.Integer(), nullable=False),
        sa.Column("content_hash", sa.String(length=64), nullable=False),
        sa.Column("manifest_hash", sa.String(length=64), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("status_file_path", sa.String(length=512)),
        sa.Column("status_file_hash", sa.String(length=64)),
        sa.Column("parser_version", sa.String(length=32), nullable=False),
        sa.Column("meta", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("activated_at", sa.DateTime()),
        sa.UniqueConstraint("source_id", "commit_sha", name="uq_snapshots_source_commit"),
    )
    op.create_table(
        "source_files",
        sa.Column("id", sa.String(length=255), primary_key=True),
        sa.Column(
            "snapshot_id",
            sa.String(length=255),
            sa.ForeignKey("source_snapshots.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("rel_path", sa.Text(), nullable=False),
        sa.Column("file_type", sa.String(length=32), nullable=False),
        sa.Column("size", sa.Integer(), nullable=False),
        sa.Column("sha256", sa.String(length=64), nullable=False),
        sa.Column("is_canonical", sa.Boolean(), nullable=False),
        sa.Column("is_translation", sa.Boolean(), nullable=False),
        sa.UniqueConstraint("snapshot_id", "rel_path", name="uq_source_files_snapshot_path"),
    )
    op.create_table(
        "source_sync_runs",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column(
            "source_id",
            sa.String(length=128),
            sa.ForeignKey("source_definitions.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("operation", sa.String(length=32), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("started_at", sa.DateTime(), nullable=False),
        sa.Column("finished_at", sa.DateTime()),
        sa.Column("from_commit", sa.String(length=40)),
        sa.Column("to_commit", sa.String(length=40)),
        sa.Column(
            "result_snapshot_id",
            sa.String(length=255),
            sa.ForeignKey("source_snapshots.id", ondelete="SET NULL"),
        ),
        sa.Column("error", sa.Text()),
        sa.Column("meta", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_table(
        "external_references",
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
        sa.Column("repository_url", sa.Text(), nullable=False),
        sa.Column("referenced_by", sa.Text(), nullable=False),
        sa.Column("reference_type", sa.String(length=32), nullable=False),
        sa.Column("commit_sha", sa.String(length=40)),
        sa.Column("branch", sa.String(length=255)),
        sa.Column("license_id", sa.String(length=128)),
        sa.Column("license_review_required", sa.Boolean(), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("discovered_at", sa.DateTime(), nullable=False),
        sa.UniqueConstraint("snapshot_id", "repository_url", name="uq_external_snapshot_url"),
    )
    op.create_table(
        "license_manifests",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column(
            "source_id",
            sa.String(length=128),
            sa.ForeignKey("source_definitions.id", ondelete="CASCADE"),
        ),
        sa.Column(
            "external_reference_id",
            sa.String(length=64),
            sa.ForeignKey("external_references.id", ondelete="CASCADE"),
        ),
        sa.Column("repository_url", sa.Text(), nullable=False),
        sa.Column("commit_sha", sa.String(length=40)),
        sa.Column("license_id", sa.String(length=128)),
        sa.Column("license_file_path", sa.Text()),
        sa.Column("detection_method", sa.String(length=32), nullable=False),
        sa.Column("confidence", sa.Float(), nullable=False),
        sa.Column("allow_local_clone", sa.Boolean(), nullable=False),
        sa.Column("allow_redistribution", sa.Boolean(), nullable=False),
        sa.Column("allow_packaging", sa.Boolean(), nullable=False),
        sa.Column("requires_review", sa.Boolean(), nullable=False),
        sa.Column("review_status", sa.String(length=32), nullable=False),
        sa.Column("detected_at", sa.DateTime(), nullable=False),
        sa.UniqueConstraint("source_id", "commit_sha", name="uq_license_source_commit"),
    )
    op.create_table(
        "source_diffs",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column(
            "source_id",
            sa.String(length=128),
            sa.ForeignKey("source_definitions.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "from_snapshot_id",
            sa.String(length=255),
            sa.ForeignKey("source_snapshots.id", ondelete="SET NULL"),
        ),
        sa.Column(
            "to_snapshot_id",
            sa.String(length=255),
            sa.ForeignKey("source_snapshots.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("from_commit", sa.String(length=40)),
        sa.Column("to_commit", sa.String(length=40), nullable=False),
        sa.Column("summary", sa.Text(), nullable=False),
        sa.Column("license_changed", sa.Boolean(), nullable=False),
        sa.Column("status_file_changed", sa.Boolean(), nullable=False),
        sa.Column("external_references_changed", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.UniqueConstraint("to_snapshot_id", name="uq_source_diffs_to_snapshot"),
    )
    op.create_table(
        "source_diff_changes",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column(
            "diff_id",
            sa.String(length=64),
            sa.ForeignKey("source_diffs.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("change_kind", sa.String(length=16), nullable=False),
        sa.Column("rel_path", sa.Text(), nullable=False),
        sa.Column("from_rel_path", sa.Text()),
        sa.Column("from_sha", sa.String(length=64)),
        sa.Column("to_sha", sa.String(length=64)),
        sa.Column("content_hash_changed", sa.Boolean(), nullable=False),
        sa.UniqueConstraint("diff_id", "rel_path", name="uq_source_diff_changes_diff_path"),
    )
    op.create_table(
        "active_snapshot_pointer",
        sa.Column(
            "source_id",
            sa.String(length=128),
            sa.ForeignKey("source_definitions.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column(
            "snapshot_id",
            sa.String(length=255),
            sa.ForeignKey("source_snapshots.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("activated_at", sa.DateTime(), nullable=False),
        sa.Column("previous_snapshot_id", sa.String(length=255)),
        sa.Column("activated_by", sa.String(length=32), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("active_snapshot_pointer")
    op.drop_table("source_diff_changes")
    op.drop_table("source_diffs")
    op.drop_table("license_manifests")
    op.drop_table("external_references")
    op.drop_table("source_sync_runs")
    op.drop_table("source_files")
    op.drop_table("source_snapshots")
    op.drop_table("source_definitions")
