"""Create S4 knowledge tables (atomizer + evidence graph).

Revision ID: 0004
Revises: 0003
Create Date: 2026-08-02
"""

from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0004"
down_revision: Union[str, Sequence[str], None] = "0003"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "extractor_registry",
        sa.Column("extractor_id", sa.String(length=64), primary_key=True),
        sa.Column("extractor_version", sa.String(length=32), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("enabled", sa.Boolean(), nullable=False),
        sa.Column("config", sa.Text(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
    )
    op.create_table(
        "atomization_runs",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column(
            "compile_run_id",
            sa.String(length=64),
            sa.ForeignKey("compile_runs.id", ondelete="CASCADE"),
            nullable=False,
        ),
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
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("context_version", sa.String(length=32), nullable=False),
        sa.Column("extractor_version", sa.String(length=32), nullable=False),
        sa.Column("prompt_version", sa.String(length=32), nullable=False),
        sa.Column("input_hash", sa.String(length=64), nullable=False),
        sa.Column("output_hash", sa.String(length=64)),
        sa.Column("started_at", sa.DateTime(), nullable=False),
        sa.Column("completed_at", sa.DateTime()),
        sa.Column("counts", sa.Text(), nullable=False),
        sa.Column("diagnostics", sa.Text(), nullable=False),
        sa.Column("incremental", sa.Boolean(), nullable=False),
        sa.Column("based_on_run_id", sa.String(length=64)),
        sa.Column("reused_atom_ids", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.UniqueConstraint(
            "compile_run_id",
            "context_version",
            "extractor_version",
            "prompt_version",
            name="uq_atomization_runs_input",
        ),
    )
    op.create_table(
        "knowledge_atoms",
        sa.Column("id", sa.String(length=255), primary_key=True),
        sa.Column(
            "run_id",
            sa.String(length=64),
            sa.ForeignKey("atomization_runs.id", ondelete="CASCADE"),
            nullable=False,
        ),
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
        sa.Column("atom_type", sa.String(length=64), nullable=False, index=True),
        sa.Column("title", sa.Text(), nullable=False),
        sa.Column("statement", sa.Text(), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("applies_to", sa.Text(), nullable=False),
        sa.Column("preconditions", sa.Text(), nullable=False),
        sa.Column("recommended_actions", sa.Text(), nullable=False),
        sa.Column("prohibited_actions", sa.Text(), nullable=False),
        sa.Column("limitations", sa.Text(), nullable=False),
        sa.Column("exceptions", sa.Text(), nullable=False),
        sa.Column("generation_method", sa.String(length=32), nullable=False),
        sa.Column("extractor_id", sa.String(length=64)),
        sa.Column("extractor_version", sa.String(length=32)),
        sa.Column("model_provider", sa.String(length=128)),
        sa.Column("model_name", sa.String(length=128)),
        sa.Column("model_version", sa.String(length=64)),
        sa.Column("prompt_id", sa.String(length=128)),
        sa.Column("prompt_version", sa.String(length=32)),
        sa.Column("confidence", sa.Float(), nullable=False),
        sa.Column("review_status", sa.String(length=32), nullable=False, index=True),
        sa.Column("review_reason", sa.Text()),
        sa.Column(
            "supersedes",
            sa.String(length=255),
            sa.ForeignKey("knowledge_atoms.id", ondelete="SET NULL"),
        ),
        sa.Column("source_compile_run", sa.String(length=64)),
        sa.Column("content_hash", sa.String(length=64), nullable=False, index=True),
        sa.Column("meta", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
    )
    op.create_table(
        "knowledge_atom_sources",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column(
            "atom_id",
            sa.String(length=255),
            sa.ForeignKey("knowledge_atoms.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column(
            "source_block_id",
            sa.String(length=255),
            sa.ForeignKey("source_blocks.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("source_compile_run", sa.String(length=64)),
        sa.Column("role", sa.String(length=32), nullable=False),
        sa.Column("span", sa.Text(), nullable=False),
        sa.UniqueConstraint("atom_id", "source_block_id", name="uq_atom_source_pair"),
    )
    op.create_table(
        "knowledge_atom_versions",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column(
            "atom_id",
            sa.String(length=255),
            sa.ForeignKey("knowledge_atoms.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("content_hash", sa.String(length=64), nullable=False),
        sa.Column("statement", sa.Text(), nullable=False),
        sa.Column("snapshot_id", sa.String(length=255), nullable=False),
        sa.Column("change_kind", sa.String(length=32), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.UniqueConstraint("atom_id", "version", name="uq_atom_version"),
    )
    op.create_table(
        "atom_review_queue",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column(
            "atom_id",
            sa.String(length=255),
            sa.ForeignKey("knowledge_atoms.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("rule_id", sa.String(length=128)),
        sa.Column("status", sa.String(length=32), nullable=False, index=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("decided_at", sa.DateTime()),
    )
    op.create_table(
        "atom_review_decisions",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column(
            "atom_id",
            sa.String(length=255),
            sa.ForeignKey("knowledge_atoms.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column("decision", sa.String(length=32), nullable=False),
        sa.Column("reviewer_type", sa.String(length=32), nullable=False),
        sa.Column("reviewer_id", sa.String(length=128), nullable=False),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("rule_id", sa.String(length=128)),
        sa.Column("decided_at", sa.DateTime(), nullable=False),
    )
    op.create_table(
        "evidence_nodes",
        sa.Column("node_id", sa.String(length=255), primary_key=True),
        sa.Column("node_type", sa.String(length=64), nullable=False, index=True),
        sa.Column("ref_id", sa.Text(), nullable=False),
        sa.Column("source_id", sa.String(length=128)),
        sa.Column("snapshot_id", sa.String(length=255)),
        sa.Column("label", sa.Text(), nullable=False),
        sa.Column("meta", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_table(
        "evidence_edges",
        sa.Column("id", sa.String(length=255), primary_key=True),
        sa.Column("edge_type", sa.String(length=64), nullable=False),
        sa.Column(
            "from_node_id",
            sa.String(length=255),
            sa.ForeignKey("evidence_nodes.node_id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "to_node_id",
            sa.String(length=255),
            sa.ForeignKey("evidence_nodes.node_id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("confidence", sa.Float(), nullable=False),
        sa.Column("creation_method", sa.String(length=32), nullable=False),
        sa.Column("creator_version", sa.String(length=32), nullable=False),
        sa.Column("evidence", sa.Text(), nullable=False),
        sa.Column("review_status", sa.String(length=32), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.UniqueConstraint(
            "from_node_id",
            "to_node_id",
            "edge_type",
            name="uq_evidence_edge_triple",
        ),
    )
    op.create_table(
        "extraction_diagnostics",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column(
            "run_id",
            sa.String(length=64),
            sa.ForeignKey("atomization_runs.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column("atom_id", sa.String(length=255)),
        sa.Column("block_id", sa.String(length=255)),
        sa.Column("level", sa.String(length=32), nullable=False),
        sa.Column("code", sa.String(length=64), nullable=False),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column("extractor_id", sa.String(length=64)),
        sa.Column("meta", sa.Text(), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("extraction_diagnostics")
    op.drop_table("evidence_edges")
    op.drop_table("evidence_nodes")
    op.drop_table("atom_review_decisions")
    op.drop_table("atom_review_queue")
    op.drop_table("knowledge_atom_versions")
    op.drop_table("knowledge_atom_sources")
    op.drop_table("knowledge_atoms")
    op.drop_table("atomization_runs")
    op.drop_table("extractor_registry")
