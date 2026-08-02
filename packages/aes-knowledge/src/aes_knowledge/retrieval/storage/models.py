"""SQLAlchemy models for S7 retrieval tables (created by 0007)."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from aes_storage.models.base import Base


class SearchDocumentModel(Base):
    """One row per current document projection (derived index, rebuildable)."""

    __tablename__ = "search_documents"

    id: Mapped[str] = mapped_column(String(255), primary_key=True)
    document_type: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    entity_id: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    entity_version: Mapped[str] = mapped_column(String(64), nullable=False)
    title: Mapped[str] = mapped_column(Text, nullable=False, default="")
    body: Mapped[str] = mapped_column(Text, nullable=False, default="")
    summary: Mapped[str] = mapped_column(Text, nullable=False, default="")
    keywords: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    heading_path: Mapped[str] = mapped_column(Text, nullable=False, default="")
    category: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    status: Mapped[str] = mapped_column(String(64), nullable=False, default="", index=True)
    authority_level: Mapped[str] = mapped_column(String(4), nullable=False, index=True)
    applies_to: Mapped[str] = mapped_column(Text, nullable=False, default="")
    source_snapshot: Mapped[str] = mapped_column(String(255), nullable=False, default="", index=True)
    source_blocks: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    evidence_level: Mapped[str] = mapped_column(String(8), nullable=False, default="")
    language: Mapped[str] = mapped_column(String(16), nullable=False, default="")
    citation_text: Mapped[str] = mapped_column(Text, nullable=False, default="")
    projection_version: Mapped[str] = mapped_column(String(16), nullable=False)
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    meta: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    updated_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)


class SearchDocumentSourceModel(Base):
    """Structured source binding: search document -> source block."""

    __tablename__ = "search_document_sources"
    __table_args__ = (
        UniqueConstraint(
            "document_id", "source_block_id", "role", name="uq_search_doc_source"
        ),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    document_id: Mapped[str] = mapped_column(
        String(255),
        ForeignKey("search_documents.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    source_block_id: Mapped[str] = mapped_column(
        String(255),
        ForeignKey("source_blocks.id", ondelete="CASCADE"),
        nullable=False,
    )
    source_snapshot_id: Mapped[str] = mapped_column(
        String(255),
        ForeignKey("source_snapshots.id", ondelete="CASCADE"),
        nullable=False,
    )
    role: Mapped[str] = mapped_column(String(32), nullable=False, default="PRIMARY")
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)


class SearchProjectionModel(Base):
    """Registry of projection versions per document type (template hashes)."""

    __tablename__ = "search_projections"
    __table_args__ = (
        UniqueConstraint(
            "projection_version", "document_type", name="uq_search_projection_version"
        ),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    projection_version: Mapped[str] = mapped_column(String(16), nullable=False)
    document_type: Mapped[str] = mapped_column(String(32), nullable=False)
    template_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)


class SearchIndexSnapshotModel(Base):
    """Immutable per-build retrieval snapshot metadata."""

    __tablename__ = "search_index_snapshots"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    projection_version: Mapped[str] = mapped_column(String(16), nullable=False)
    tokenizer_version: Mapped[str] = mapped_column(String(32), nullable=False)
    embedding_provider: Mapped[str] = mapped_column(String(128), nullable=False, default="")
    embedding_model: Mapped[str] = mapped_column(String(128), nullable=False, default="")
    embedding_dimension: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    vector_store_version: Mapped[str] = mapped_column(String(32), nullable=False, default="")
    fusion_algorithm: Mapped[str] = mapped_column(String(32), nullable=False, default="RRF")
    fusion_version: Mapped[str] = mapped_column(String(32), nullable=False, default="rrf-v1")
    reranker_config: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    document_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    document_type_counts: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False, unique=True, index=True)
    incremental: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    based_on_snapshot: Mapped[str | None] = mapped_column(String(64))
    diagnostics: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    activated_at: Mapped[datetime | None] = mapped_column(DateTime)


class SearchIndexMemberModel(Base):
    """Membership of a document version inside a snapshot."""

    __tablename__ = "search_index_members"
    __table_args__ = (
        UniqueConstraint(
            "snapshot_id", "document_id", name="uq_search_index_member"
        ),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    snapshot_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("search_index_snapshots.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    document_id: Mapped[str] = mapped_column(
        String(255),
        ForeignKey("search_documents.id", ondelete="CASCADE"),
        nullable=False,
    )
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="ACTIVE")
    indexed_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)


class SparseIndexMetadataModel(Base):
    """FTS5 virtual-table registration per snapshot."""

    __tablename__ = "sparse_index_metadata"
    __table_args__ = (
        UniqueConstraint("snapshot_id", "table_name", name="uq_sparse_index_table"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    snapshot_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("search_index_snapshots.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    table_name: Mapped[str] = mapped_column(String(128), nullable=False)
    tokenizer_version: Mapped[str] = mapped_column(String(32), nullable=False)
    row_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)


class DenseIndexMetadataModel(Base):
    """Vector index metadata per snapshot; vectors live in LanceDB/local store."""

    __tablename__ = "dense_index_metadata"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    snapshot_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("search_index_snapshots.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
        index=True,
    )
    store_uri: Mapped[str] = mapped_column(Text, nullable=False)
    store_backend: Mapped[str] = mapped_column(String(32), nullable=False, default="lancedb")
    provider: Mapped[str] = mapped_column(String(128), nullable=False, default="")
    model: Mapped[str] = mapped_column(String(128), nullable=False, default="")
    dimension: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    row_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)


class RetrievalConfigModel(Base):
    """Active retrieval configuration (activation pointer + versions)."""

    __tablename__ = "retrieval_configs"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    active_snapshot_id: Mapped[str | None] = mapped_column(
        String(64),
        ForeignKey("search_index_snapshots.id", ondelete="SET NULL"),
    )
    projection_version: Mapped[str] = mapped_column(String(16), nullable=False)
    tokenizer_version: Mapped[str] = mapped_column(String(32), nullable=False)
    embedding_provider: Mapped[str] = mapped_column(String(128), nullable=False, default="")
    embedding_model: Mapped[str] = mapped_column(String(128), nullable=False, default="")
    embedding_dimension: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    vector_store_version: Mapped[str] = mapped_column(String(32), nullable=False, default="")
    fusion_algorithm: Mapped[str] = mapped_column(String(32), nullable=False, default="RRF")
    fusion_version: Mapped[str] = mapped_column(String(32), nullable=False, default="rrf-v1")
    reranker_provider: Mapped[str] = mapped_column(String(128), nullable=False, default="")
    reranker_model: Mapped[str] = mapped_column(String(128), nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)


class SearchRunModel(Base):
    """One immutable query execution record."""

    __tablename__ = "search_runs"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    query: Mapped[str] = mapped_column(Text, nullable=False)
    normalized_query: Mapped[str] = mapped_column(Text, nullable=False, default="")
    query_type: Mapped[str] = mapped_column(String(32), nullable=False, default="UNKNOWN")
    index_snapshot_id: Mapped[str | None] = mapped_column(
        String(64),
        ForeignKey("search_index_snapshots.id", ondelete="SET NULL"),
    )
    config_id: Mapped[str | None] = mapped_column(String(64))
    top_k: Mapped[int] = mapped_column(Integer, nullable=False, default=10)
    started_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime)
    latency_ms: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    counts: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    diagnostics: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="COMPLETED")


class SearchResultModel(Base):
    """One ranked result row inside a search run."""

    __tablename__ = "search_results"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    run_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("search_runs.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    rank: Mapped[int] = mapped_column(Integer, nullable=False)
    document_id: Mapped[str] = mapped_column(String(255), nullable=False)
    document_type: Mapped[str] = mapped_column(String(32), nullable=False)
    entity_id: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    entity_version: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    title: Mapped[str] = mapped_column(Text, nullable=False, default="")
    heading_path: Mapped[str] = mapped_column(Text, nullable=False, default="")
    status: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    authority_level: Mapped[str] = mapped_column(String(4), nullable=False)
    evidence_level: Mapped[str] = mapped_column(String(8), nullable=False, default="")
    relevance_score: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    source: Mapped[str] = mapped_column(String(16), nullable=False, default="fusion")
    group: Mapped[str] = mapped_column(String(16), nullable=False, default="regular")
    per_source_ranks: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    excerpt: Mapped[str] = mapped_column(Text, nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)


class SearchCitationModel(Base):
    """Citation captured at search time; validates against source blocks."""

    __tablename__ = "search_citations"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    run_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("search_runs.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    result_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("search_results.id", ondelete="CASCADE"),
        nullable=False,
    )
    document_id: Mapped[str] = mapped_column(String(255), nullable=False)
    entity_id: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    entity_version: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    document_type: Mapped[str] = mapped_column(String(32), nullable=False)
    source_snapshot_id: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    source_file: Mapped[str] = mapped_column(Text, nullable=False, default="")
    source_block_ids: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    source_locations: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    rule_id: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    experiment_id: Mapped[str] = mapped_column(String(128), nullable=False, default="")
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    citation_text: Mapped[str] = mapped_column(Text, nullable=False, default="")
    valid: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    validation_reason: Mapped[str] = mapped_column(Text, nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)


class RetrievalDatasetModel(Base):
    """Evaluation dataset header."""

    __tablename__ = "retrieval_datasets"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    dataset_id: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    version: Mapped[str] = mapped_column(String(32), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    source: Mapped[str] = mapped_column(Text, nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)


class RetrievalCaseModel(Base):
    """One evaluation case (query + relevance + forbidden labels)."""

    __tablename__ = "retrieval_cases"
    __table_args__ = (
        UniqueConstraint("dataset_id", "case_id", name="uq_retrieval_case"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    dataset_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("retrieval_datasets.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    case_id: Mapped[str] = mapped_column(String(128), nullable=False)
    query: Mapped[str] = mapped_column(Text, nullable=False)
    query_type: Mapped[str] = mapped_column(String(32), nullable=False, default="UNKNOWN")
    language: Mapped[str] = mapped_column(String(16), nullable=False, default="")
    filters: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    expected_exact_ids: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    relevant_documents: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    relevance_grades: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    forbidden_documents: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    expected_authority: Mapped[str] = mapped_column(String(8), nullable=False, default="")
    expected_citations: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    notes: Mapped[str] = mapped_column(Text, nullable=False, default="")
    source: Mapped[str] = mapped_column(Text, nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)


class RetrievalRelevanceLabelModel(Base):
    """Explicit relevance labels per case (grade 0-3; forbidden flag)."""

    __tablename__ = "retrieval_relevance_labels"
    __table_args__ = (
        UniqueConstraint(
            "dataset_id", "case_id", "document_id", name="uq_retrieval_label"
        ),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    dataset_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("retrieval_datasets.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    case_id: Mapped[str] = mapped_column(String(128), nullable=False)
    document_id: Mapped[str] = mapped_column(String(255), nullable=False)
    grade: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    forbidden: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)


class RetrievalEvalRunModel(Base):
    """One evaluation execution across one or more retrieval configs."""

    __tablename__ = "retrieval_eval_runs"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    eval_run_id: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    dataset_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("retrieval_datasets.id", ondelete="CASCADE"),
        nullable=False,
    )
    snapshot_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("search_index_snapshots.id", ondelete="SET NULL"),
    )
    top_k: Mapped[int] = mapped_column(Integer, nullable=False, default=10)
    started_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="RUNNING")
    diagnostics: Mapped[str] = mapped_column(Text, nullable=False, default="[]")


class RetrievalMetricModel(Base):
    """Per-config metric row inside an evaluation run."""

    __tablename__ = "retrieval_metrics"
    __table_args__ = (
        UniqueConstraint(
            "eval_run_id", "config_name", name="uq_retrieval_metric_config"
        ),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    eval_run_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("retrieval_eval_runs.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    config_name: Mapped[str] = mapped_column(String(64), nullable=False)
    payload: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)


class RetrievalDiagnosticModel(Base):
    """Diagnostics emitted during evaluation (per case / config)."""

    __tablename__ = "retrieval_diagnostics"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    eval_run_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("retrieval_eval_runs.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    case_id: Mapped[str] = mapped_column(String(128), nullable=False, default="")
    config_name: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    level: Mapped[str] = mapped_column(String(16), nullable=False, default="WARN")
    message: Mapped[str] = mapped_column(Text, nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
