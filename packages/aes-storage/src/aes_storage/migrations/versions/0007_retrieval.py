"""Create S7 retrieval and retrieval-evaluation tables.

Revision ID: 0007
Revises: 0006
Create Date: 2026-08-02
"""

from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0007"
down_revision: Union[str, Sequence[str], None] = "0006"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "search_documents",
        sa.Column("id", sa.String(length=255), primary_key=True),
        sa.Column("document_type", sa.String(length=32), nullable=False, index=True),
        sa.Column("entity_id", sa.String(length=255), nullable=False, index=True),
        sa.Column("entity_version", sa.String(length=64), nullable=False),
        sa.Column("title", sa.Text(), nullable=False, server_default=""),
        sa.Column("body", sa.Text(), nullable=False, server_default=""),
        sa.Column("summary", sa.Text(), nullable=False, server_default=""),
        sa.Column("keywords", sa.Text(), nullable=False, server_default="[]"),
        sa.Column("heading_path", sa.Text(), nullable=False, server_default=""),
        sa.Column("category", sa.String(length=255), nullable=False, server_default=""),
        sa.Column("status", sa.String(length=64), nullable=False, server_default="", index=True),
        sa.Column("authority_level", sa.String(length=4), nullable=False, index=True),
        sa.Column("applies_to", sa.Text(), nullable=False, server_default=""),
        sa.Column("source_snapshot", sa.String(length=255), nullable=False, server_default="", index=True),
        sa.Column("source_blocks", sa.Text(), nullable=False, server_default="[]"),
        sa.Column("evidence_level", sa.String(length=8), nullable=False, server_default=""),
        sa.Column("language", sa.String(length=16), nullable=False, server_default=""),
        sa.Column("citation_text", sa.Text(), nullable=False, server_default=""),
        sa.Column("projection_version", sa.String(length=16), nullable=False),
        sa.Column("content_hash", sa.String(length=64), nullable=False, index=True),
        sa.Column("meta", sa.Text(), nullable=False, server_default="{}"),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
    )
    op.create_table(
        "search_document_sources",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column(
            "document_id",
            sa.String(length=255),
            sa.ForeignKey("search_documents.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column(
            "source_block_id",
            sa.String(length=255),
            sa.ForeignKey("source_blocks.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "source_snapshot_id",
            sa.String(length=255),
            sa.ForeignKey("source_snapshots.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("role", sa.String(length=32), nullable=False, server_default="PRIMARY"),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.UniqueConstraint(
            "document_id", "source_block_id", "role", name="uq_search_doc_source"
        ),
    )
    op.create_table(
        "search_projections",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("projection_version", sa.String(length=16), nullable=False),
        sa.Column("document_type", sa.String(length=32), nullable=False),
        sa.Column("template_hash", sa.String(length=64), nullable=False),
        sa.Column("description", sa.Text(), nullable=False, server_default=""),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.UniqueConstraint(
            "projection_version", "document_type", name="uq_search_projection_version"
        ),
    )
    op.create_table(
        "search_index_snapshots",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("status", sa.String(length=32), nullable=False, index=True),
        sa.Column("projection_version", sa.String(length=16), nullable=False),
        sa.Column("tokenizer_version", sa.String(length=32), nullable=False),
        sa.Column("embedding_provider", sa.String(length=128), nullable=False, server_default=""),
        sa.Column("embedding_model", sa.String(length=128), nullable=False, server_default=""),
        sa.Column("embedding_dimension", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("vector_store_version", sa.String(length=32), nullable=False, server_default=""),
        sa.Column("fusion_algorithm", sa.String(length=32), nullable=False, server_default="RRF"),
        sa.Column("fusion_version", sa.String(length=32), nullable=False, server_default="rrf-v1"),
        sa.Column("reranker_config", sa.Text(), nullable=False, server_default="{}"),
        sa.Column("document_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("document_type_counts", sa.Text(), nullable=False, server_default="{}"),
        sa.Column("content_hash", sa.String(length=64), nullable=False, unique=True, index=True),
        sa.Column("incremental", sa.Boolean(), nullable=False, server_default="0"),
        sa.Column("based_on_snapshot", sa.String(length=64)),
        sa.Column("diagnostics", sa.Text(), nullable=False, server_default="[]"),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("activated_at", sa.DateTime()),
    )
    op.create_table(
        "search_index_members",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column(
            "snapshot_id",
            sa.String(length=64),
            sa.ForeignKey("search_index_snapshots.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column(
            "document_id",
            sa.String(length=255),
            sa.ForeignKey("search_documents.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("content_hash", sa.String(length=64), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False, server_default="ACTIVE"),
        sa.Column("indexed_at", sa.DateTime(), nullable=False),
        sa.UniqueConstraint(
            "snapshot_id", "document_id", name="uq_search_index_member"
        ),
    )
    op.create_table(
        "sparse_index_metadata",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column(
            "snapshot_id",
            sa.String(length=64),
            sa.ForeignKey("search_index_snapshots.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column("table_name", sa.String(length=128), nullable=False),
        sa.Column("tokenizer_version", sa.String(length=32), nullable=False),
        sa.Column("row_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("content_hash", sa.String(length=64), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.UniqueConstraint(
            "snapshot_id", "table_name", name="uq_sparse_index_table"
        ),
    )
    op.create_table(
        "dense_index_metadata",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column(
            "snapshot_id",
            sa.String(length=64),
            sa.ForeignKey("search_index_snapshots.id", ondelete="CASCADE"),
            nullable=False,
            unique=True,
            index=True,
        ),
        sa.Column("store_uri", sa.Text(), nullable=False),
        sa.Column("store_backend", sa.String(length=32), nullable=False, server_default="lancedb"),
        sa.Column("provider", sa.String(length=128), nullable=False, server_default=""),
        sa.Column("model", sa.String(length=128), nullable=False, server_default=""),
        sa.Column("dimension", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("row_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("content_hash", sa.String(length=64), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_table(
        "retrieval_configs",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column(
            "active_snapshot_id",
            sa.String(length=64),
            sa.ForeignKey("search_index_snapshots.id", ondelete="SET NULL"),
        ),
        sa.Column("projection_version", sa.String(length=16), nullable=False),
        sa.Column("tokenizer_version", sa.String(length=32), nullable=False),
        sa.Column("embedding_provider", sa.String(length=128), nullable=False, server_default=""),
        sa.Column("embedding_model", sa.String(length=128), nullable=False, server_default=""),
        sa.Column("embedding_dimension", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("vector_store_version", sa.String(length=32), nullable=False, server_default=""),
        sa.Column("fusion_algorithm", sa.String(length=32), nullable=False, server_default="RRF"),
        sa.Column("fusion_version", sa.String(length=32), nullable=False, server_default="rrf-v1"),
        sa.Column("reranker_provider", sa.String(length=128), nullable=False, server_default=""),
        sa.Column("reranker_model", sa.String(length=128), nullable=False, server_default=""),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
    )
    op.create_table(
        "search_runs",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("query", sa.Text(), nullable=False),
        sa.Column("normalized_query", sa.Text(), nullable=False, server_default=""),
        sa.Column("query_type", sa.String(length=32), nullable=False, server_default="UNKNOWN"),
        sa.Column(
            "index_snapshot_id",
            sa.String(length=64),
            sa.ForeignKey("search_index_snapshots.id", ondelete="SET NULL"),
        ),
        sa.Column("config_id", sa.String(length=64)),
        sa.Column("top_k", sa.Integer(), nullable=False, server_default="10"),
        sa.Column("started_at", sa.DateTime(), nullable=False),
        sa.Column("completed_at", sa.DateTime()),
        sa.Column("latency_ms", sa.Float(), nullable=False, server_default="0"),
        sa.Column("counts", sa.Text(), nullable=False, server_default="{}"),
        sa.Column("diagnostics", sa.Text(), nullable=False, server_default="[]"),
        sa.Column("status", sa.String(length=16), nullable=False, server_default="COMPLETED"),
    )
    op.create_table(
        "search_results",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column(
            "run_id",
            sa.String(length=64),
            sa.ForeignKey("search_runs.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column("rank", sa.Integer(), nullable=False),
        sa.Column("document_id", sa.String(length=255), nullable=False),
        sa.Column("document_type", sa.String(length=32), nullable=False),
        sa.Column("entity_id", sa.String(length=255), nullable=False, server_default=""),
        sa.Column("entity_version", sa.String(length=64), nullable=False, server_default=""),
        sa.Column("title", sa.Text(), nullable=False, server_default=""),
        sa.Column("heading_path", sa.Text(), nullable=False, server_default=""),
        sa.Column("status", sa.String(length=64), nullable=False, server_default=""),
        sa.Column("authority_level", sa.String(length=4), nullable=False),
        sa.Column("evidence_level", sa.String(length=8), nullable=False, server_default=""),
        sa.Column("relevance_score", sa.Float(), nullable=False, server_default="0"),
        sa.Column("source", sa.String(length=16), nullable=False, server_default="fusion"),
        sa.Column("group", sa.String(length=16), nullable=False, server_default="regular"),
        sa.Column("per_source_ranks", sa.Text(), nullable=False, server_default="{}"),
        sa.Column("excerpt", sa.Text(), nullable=False, server_default=""),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_table(
        "search_citations",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column(
            "run_id",
            sa.String(length=64),
            sa.ForeignKey("search_runs.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column(
            "result_id",
            sa.String(length=64),
            sa.ForeignKey("search_results.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("document_id", sa.String(length=255), nullable=False),
        sa.Column("entity_id", sa.String(length=255), nullable=False, server_default=""),
        sa.Column("entity_version", sa.String(length=64), nullable=False, server_default=""),
        sa.Column("document_type", sa.String(length=32), nullable=False),
        sa.Column("source_snapshot_id", sa.String(length=255), nullable=False, server_default=""),
        sa.Column("source_file", sa.Text(), nullable=False, server_default=""),
        sa.Column("source_block_ids", sa.Text(), nullable=False, server_default="[]"),
        sa.Column("source_locations", sa.Text(), nullable=False, server_default="[]"),
        sa.Column("rule_id", sa.String(length=64), nullable=False, server_default=""),
        sa.Column("experiment_id", sa.String(length=128), nullable=False, server_default=""),
        sa.Column("content_hash", sa.String(length=64), nullable=False, server_default=""),
        sa.Column("citation_text", sa.Text(), nullable=False, server_default=""),
        sa.Column("valid", sa.Boolean(), nullable=False, server_default="0"),
        sa.Column("validation_reason", sa.Text(), nullable=False, server_default=""),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_table(
        "retrieval_datasets",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("dataset_id", sa.String(length=64), nullable=False, unique=True),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("version", sa.String(length=32), nullable=False),
        sa.Column("description", sa.Text(), nullable=False, server_default=""),
        sa.Column("source", sa.Text(), nullable=False, server_default=""),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_table(
        "retrieval_cases",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column(
            "dataset_id",
            sa.String(length=64),
            sa.ForeignKey("retrieval_datasets.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column("case_id", sa.String(length=128), nullable=False),
        sa.Column("query", sa.Text(), nullable=False),
        sa.Column("query_type", sa.String(length=32), nullable=False, server_default="UNKNOWN"),
        sa.Column("language", sa.String(length=16), nullable=False, server_default=""),
        sa.Column("filters", sa.Text(), nullable=False, server_default="{}"),
        sa.Column("expected_exact_ids", sa.Text(), nullable=False, server_default="[]"),
        sa.Column("relevant_documents", sa.Text(), nullable=False, server_default="[]"),
        sa.Column("relevance_grades", sa.Text(), nullable=False, server_default="{}"),
        sa.Column("forbidden_documents", sa.Text(), nullable=False, server_default="[]"),
        sa.Column("expected_authority", sa.String(length=8), nullable=False, server_default=""),
        sa.Column("expected_citations", sa.Text(), nullable=False, server_default="[]"),
        sa.Column("notes", sa.Text(), nullable=False, server_default=""),
        sa.Column("source", sa.Text(), nullable=False, server_default=""),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.UniqueConstraint("dataset_id", "case_id", name="uq_retrieval_case"),
    )
    op.create_table(
        "retrieval_relevance_labels",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column(
            "dataset_id",
            sa.String(length=64),
            sa.ForeignKey("retrieval_datasets.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column("case_id", sa.String(length=128), nullable=False),
        sa.Column("document_id", sa.String(length=255), nullable=False),
        sa.Column("grade", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("forbidden", sa.Boolean(), nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.UniqueConstraint(
            "dataset_id", "case_id", "document_id", name="uq_retrieval_label"
        ),
    )
    op.create_table(
        "retrieval_eval_runs",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("eval_run_id", sa.String(length=64), nullable=False, unique=True),
        sa.Column(
            "dataset_id",
            sa.String(length=64),
            sa.ForeignKey("retrieval_datasets.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "snapshot_id",
            sa.String(length=64),
            sa.ForeignKey("search_index_snapshots.id", ondelete="SET NULL"),
        ),
        sa.Column("top_k", sa.Integer(), nullable=False, server_default="10"),
        sa.Column("started_at", sa.DateTime(), nullable=False),
        sa.Column("completed_at", sa.DateTime()),
        sa.Column("status", sa.String(length=16), nullable=False, server_default="RUNNING"),
        sa.Column("diagnostics", sa.Text(), nullable=False, server_default="[]"),
    )
    op.create_table(
        "retrieval_metrics",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column(
            "eval_run_id",
            sa.String(length=64),
            sa.ForeignKey("retrieval_eval_runs.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column("config_name", sa.String(length=64), nullable=False),
        sa.Column("payload", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.UniqueConstraint(
            "eval_run_id", "config_name", name="uq_retrieval_metric_config"
        ),
    )
    op.create_table(
        "retrieval_diagnostics",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column(
            "eval_run_id",
            sa.String(length=64),
            sa.ForeignKey("retrieval_eval_runs.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column("case_id", sa.String(length=128), nullable=False, server_default=""),
        sa.Column("config_name", sa.String(length=64), nullable=False, server_default=""),
        sa.Column("level", sa.String(length=16), nullable=False, server_default="WARN"),
        sa.Column("message", sa.Text(), nullable=False, server_default=""),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )


def downgrade() -> None:
    for table in (
        "retrieval_diagnostics",
        "retrieval_metrics",
        "retrieval_eval_runs",
        "retrieval_relevance_labels",
        "retrieval_cases",
        "retrieval_datasets",
        "search_citations",
        "search_results",
        "search_runs",
        "retrieval_configs",
        "dense_index_metadata",
        "sparse_index_metadata",
        "search_index_members",
        "search_index_snapshots",
        "search_projections",
        "search_document_sources",
        "search_documents",
    ):
        op.drop_table(table)
