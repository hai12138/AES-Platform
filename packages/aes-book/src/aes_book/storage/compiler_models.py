"""SQLAlchemy models for the S3 Book Compiler tables (created by 0003)."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from aes_storage.models.base import Base


class CompileRunModel(Base):
    __tablename__ = "compile_runs"
    __table_args__ = (
        UniqueConstraint(
            "snapshot_id",
            "compiler_version",
            "config_hash",
            name="uq_compile_runs_snapshot_version_config",
        ),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    source_id: Mapped[str] = mapped_column(
        String(128),
        ForeignKey("source_definitions.id", ondelete="CASCADE"),
        nullable=False,
    )
    snapshot_id: Mapped[str] = mapped_column(
        String(255),
        ForeignKey("source_snapshots.id", ondelete="CASCADE"),
        nullable=False,
    )
    compiler_version: Mapped[str] = mapped_column(String(32), nullable=False)
    parser_version: Mapped[str] = mapped_column(String(128), nullable=False)
    config_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    started_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime)
    input_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    output_hash: Mapped[str | None] = mapped_column(String(64))
    file_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    succeeded_file_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    failed_file_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    block_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    block_counts: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    warnings: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    errors: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    usable: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    incremental: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    based_on_run_id: Mapped[str | None] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)


class SourceDocumentModel(Base):
    __tablename__ = "source_documents"
    __table_args__ = (
        UniqueConstraint("compile_run_id", "file_path", name="uq_source_documents_run_path"),
    )

    id: Mapped[str] = mapped_column(String(255), primary_key=True)
    compile_run_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("compile_runs.id", ondelete="CASCADE"),
        nullable=False,
    )
    snapshot_id: Mapped[str] = mapped_column(
        String(255),
        ForeignKey("source_snapshots.id", ondelete="CASCADE"),
        nullable=False,
    )
    file_path: Mapped[str] = mapped_column(Text, nullable=False)
    file_class: Mapped[str] = mapped_column(String(32), nullable=False)
    file_type: Mapped[str] = mapped_column(String(32), nullable=False)
    sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    size: Mapped[int] = mapped_column(Integer, nullable=False)
    line_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    block_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    document_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)


class SourceBlockModel(Base):
    __tablename__ = "source_blocks"
    __table_args__ = (
        UniqueConstraint("compile_run_id", "document_id", "ordinal", name="uq_source_blocks_run_doc_ordinal"),
    )

    id: Mapped[str] = mapped_column(String(255), primary_key=True)
    compile_run_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("compile_runs.id", ondelete="CASCADE"),
        nullable=False,
    )
    snapshot_id: Mapped[str] = mapped_column(
        String(255),
        ForeignKey("source_snapshots.id", ondelete="CASCADE"),
        nullable=False,
    )
    file_path: Mapped[str] = mapped_column(Text, nullable=False, default="")
    document_id: Mapped[str] = mapped_column(
        String(255),
        ForeignKey("source_documents.id", ondelete="CASCADE"),
        nullable=False,
    )
    logical_block_id: Mapped[str | None] = mapped_column(String(255), index=True)
    block_type: Mapped[str] = mapped_column(String(64), nullable=False)
    ordinal: Mapped[int] = mapped_column(Integer, nullable=False)
    heading_path: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    parent_block_id: Mapped[str | None] = mapped_column(
        String(255),
        ForeignKey("source_blocks.id", ondelete="SET NULL"),
    )
    previous_block_id: Mapped[str | None] = mapped_column(String(255))
    next_block_id: Mapped[str | None] = mapped_column(String(255))
    start_line: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    end_line: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    start_col: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    end_col: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    ast_path: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    raw_content: Mapped[str] = mapped_column(Text, nullable=False, default="")
    normalized_content: Mapped[str] = mapped_column(Text, nullable=False, default="")
    raw_content_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    language: Mapped[str | None] = mapped_column(String(64))
    meta: Mapped[str] = mapped_column(Text, nullable=False, default="{}")


class SourceBlockEdgeModel(Base):
    __tablename__ = "source_block_edges"
    __table_args__ = (
        UniqueConstraint("from_block_id", "to_block_id", "edge_type", name="uq_block_edges_triple"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    compile_run_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("compile_runs.id", ondelete="CASCADE"),
        nullable=False,
    )
    snapshot_id: Mapped[str] = mapped_column(
        String(255),
        ForeignKey("source_snapshots.id", ondelete="CASCADE"),
        nullable=False,
    )
    from_block_id: Mapped[str] = mapped_column(
        String(255),
        ForeignKey("source_blocks.id", ondelete="CASCADE"),
        nullable=False,
    )
    to_block_id: Mapped[str] = mapped_column(
        String(255),
        ForeignKey("source_blocks.id", ondelete="CASCADE"),
        nullable=False,
    )
    edge_type: Mapped[str] = mapped_column(String(32), nullable=False)


class SourceBlockAnnotationModel(Base):
    __tablename__ = "source_block_annotations"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    compile_run_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("compile_runs.id", ondelete="CASCADE"),
        nullable=False,
    )
    block_id: Mapped[str] = mapped_column(
        String(255),
        ForeignKey("source_blocks.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    annotation_type: Mapped[str] = mapped_column(String(64), nullable=False)
    value: Mapped[str] = mapped_column(Text, nullable=False, default="")
    line_no: Mapped[int | None] = mapped_column(Integer)
    meta: Mapped[str] = mapped_column(Text, nullable=False, default="{}")


class SourceResourceModel(Base):
    __tablename__ = "source_resources"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    compile_run_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("compile_runs.id", ondelete="CASCADE"),
        nullable=False,
    )
    snapshot_id: Mapped[str] = mapped_column(
        String(255),
        ForeignKey("source_snapshots.id", ondelete="CASCADE"),
        nullable=False,
    )
    referenced_by_block_id: Mapped[str] = mapped_column(
        String(255),
        ForeignKey("source_blocks.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    resource_path: Mapped[str] = mapped_column(Text, nullable=False)
    kind: Mapped[str] = mapped_column(String(64), nullable=False)
    target_type: Mapped[str] = mapped_column(String(32), nullable=False)
    exists: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    inside_snapshot: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    is_remote: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    referenced_raw: Mapped[str] = mapped_column(Text, nullable=False, default="")
    meta: Mapped[str] = mapped_column(Text, nullable=False, default="{}")


class CompileDiagnosticModel(Base):
    __tablename__ = "compile_diagnostics"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    compile_run_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("compile_runs.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    document_id: Mapped[str | None] = mapped_column(
        String(255),
        ForeignKey("source_documents.id", ondelete="SET NULL"),
    )
    block_id: Mapped[str | None] = mapped_column(
        String(255),
        ForeignKey("source_blocks.id", ondelete="SET NULL"),
    )
    level: Mapped[str] = mapped_column(String(32), nullable=False)
    code: Mapped[str] = mapped_column(String(64), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    line_no: Mapped[int | None] = mapped_column(Integer)
    meta: Mapped[str] = mapped_column(Text, nullable=False, default="{}")


class BlockIdentityMappingModel(Base):
    __tablename__ = "block_identity_mappings"
    __table_args__ = (
        UniqueConstraint("snapshot_id", "block_id", name="uq_block_identity_snapshot_block"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    snapshot_id: Mapped[str] = mapped_column(
        String(255),
        ForeignKey("source_snapshots.id", ondelete="CASCADE"),
        nullable=False,
    )
    block_id: Mapped[str | None] = mapped_column(
        String(255),
        ForeignKey("source_blocks.id", ondelete="CASCADE"),
    )
    logical_block_id: Mapped[str | None] = mapped_column(String(255), index=True)
    previous_snapshot_id: Mapped[str | None] = mapped_column(String(255))
    previous_block_id: Mapped[str | None] = mapped_column(String(255))
    match_kind: Mapped[str] = mapped_column(String(32), nullable=False)
    content_hash: Mapped[str | None] = mapped_column(String(64))


__all__ = [
    "CompileRunModel",
    "SourceDocumentModel",
    "SourceBlockModel",
    "SourceBlockEdgeModel",
    "SourceBlockAnnotationModel",
    "SourceResourceModel",
    "CompileDiagnosticModel",
    "BlockIdentityMappingModel",
]
