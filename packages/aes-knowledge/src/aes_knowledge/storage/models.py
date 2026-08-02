"""SQLAlchemy models for S4 knowledge tables (created by 0004)."""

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


class AtomizationRunModel(Base):
    __tablename__ = "atomization_runs"
    __table_args__ = (
        UniqueConstraint(
            "compile_run_id",
            "context_version",
            "extractor_version",
            "prompt_version",
            name="uq_atomization_runs_input",
        ),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    compile_run_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("compile_runs.id", ondelete="CASCADE"),
        nullable=False,
    )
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
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    context_version: Mapped[str] = mapped_column(String(32), nullable=False)
    extractor_version: Mapped[str] = mapped_column(String(32), nullable=False)
    prompt_version: Mapped[str] = mapped_column(String(32), nullable=False)
    input_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    output_hash: Mapped[str | None] = mapped_column(String(64))
    started_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime)
    counts: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    diagnostics: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    incremental: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    based_on_run_id: Mapped[str | None] = mapped_column(String(64))
    reused_atom_ids: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)


class KnowledgeAtomModel(Base):
    __tablename__ = "knowledge_atoms"

    id: Mapped[str] = mapped_column(String(255), primary_key=True)
    run_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("atomization_runs.id", ondelete="CASCADE"),
        nullable=False,
    )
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
    atom_type: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    title: Mapped[str] = mapped_column(Text, nullable=False)
    statement: Mapped[str] = mapped_column(Text, nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    applies_to: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    preconditions: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    recommended_actions: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    prohibited_actions: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    limitations: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    exceptions: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    generation_method: Mapped[str] = mapped_column(String(32), nullable=False)
    extractor_id: Mapped[str | None] = mapped_column(String(64))
    extractor_version: Mapped[str | None] = mapped_column(String(32))
    model_provider: Mapped[str | None] = mapped_column(String(128))
    model_name: Mapped[str | None] = mapped_column(String(128))
    model_version: Mapped[str | None] = mapped_column(String(64))
    prompt_id: Mapped[str | None] = mapped_column(String(128))
    prompt_version: Mapped[str | None] = mapped_column(String(32))
    confidence: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    review_status: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    review_reason: Mapped[str | None] = mapped_column(Text)
    supersedes: Mapped[str | None] = mapped_column(
        String(255),
        ForeignKey("knowledge_atoms.id", ondelete="SET NULL"),
    )
    source_compile_run: Mapped[str | None] = mapped_column(String(64))
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    meta: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)


class KnowledgeAtomSourceModel(Base):
    __tablename__ = "knowledge_atom_sources"
    __table_args__ = (
        UniqueConstraint("atom_id", "source_block_id", name="uq_atom_source_pair"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    atom_id: Mapped[str] = mapped_column(
        String(255),
        ForeignKey("knowledge_atoms.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    source_block_id: Mapped[str] = mapped_column(
        String(255),
        ForeignKey("source_blocks.id", ondelete="CASCADE"),
        nullable=False,
    )
    source_compile_run: Mapped[str | None] = mapped_column(String(64))
    role: Mapped[str] = mapped_column(String(32), nullable=False, default="PRIMARY")
    span: Mapped[str] = mapped_column(Text, nullable=False, default="{}")


class KnowledgeAtomVersionModel(Base):
    __tablename__ = "knowledge_atom_versions"
    __table_args__ = (UniqueConstraint("atom_id", "version", name="uq_atom_version"),)

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    atom_id: Mapped[str] = mapped_column(
        String(255),
        ForeignKey("knowledge_atoms.id", ondelete="CASCADE"),
        nullable=False,
    )
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    statement: Mapped[str] = mapped_column(Text, nullable=False)
    snapshot_id: Mapped[str] = mapped_column(String(255), nullable=False)
    change_kind: Mapped[str] = mapped_column(String(32), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)


class AtomReviewQueueModel(Base):
    __tablename__ = "atom_review_queue"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    atom_id: Mapped[str] = mapped_column(
        String(255),
        ForeignKey("knowledge_atoms.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    rule_id: Mapped[str | None] = mapped_column(String(128))
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="PENDING", index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    decided_at: Mapped[datetime | None] = mapped_column(DateTime)


class AtomReviewDecisionModel(Base):
    __tablename__ = "atom_review_decisions"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    atom_id: Mapped[str] = mapped_column(
        String(255),
        ForeignKey("knowledge_atoms.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    decision: Mapped[str] = mapped_column(String(32), nullable=False)
    reviewer_type: Mapped[str] = mapped_column(String(32), nullable=False)
    reviewer_id: Mapped[str] = mapped_column(String(128), nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    rule_id: Mapped[str | None] = mapped_column(String(128))
    decided_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)


class EvidenceNodeModel(Base):
    __tablename__ = "evidence_nodes"

    node_id: Mapped[str] = mapped_column(String(255), primary_key=True)
    node_type: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    ref_id: Mapped[str] = mapped_column(Text, nullable=False)
    source_id: Mapped[str | None] = mapped_column(String(128))
    snapshot_id: Mapped[str | None] = mapped_column(String(255))
    label: Mapped[str] = mapped_column(Text, nullable=False, default="")
    meta: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)


class EvidenceEdgeModel(Base):
    __tablename__ = "evidence_edges"
    __table_args__ = (
        UniqueConstraint("from_node_id", "to_node_id", "edge_type", name="uq_evidence_edge_triple"),
    )

    id: Mapped[str] = mapped_column(String(255), primary_key=True)
    edge_type: Mapped[str] = mapped_column(String(64), nullable=False)
    from_node_id: Mapped[str] = mapped_column(
        String(255),
        ForeignKey("evidence_nodes.node_id", ondelete="CASCADE"),
        nullable=False,
    )
    to_node_id: Mapped[str] = mapped_column(
        String(255),
        ForeignKey("evidence_nodes.node_id", ondelete="CASCADE"),
        nullable=False,
    )
    confidence: Mapped[float] = mapped_column(Float, nullable=False, default=1.0)
    creation_method: Mapped[str] = mapped_column(String(32), nullable=False)
    creator_version: Mapped[str] = mapped_column(String(32), nullable=False)
    evidence: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    review_status: Mapped[str] = mapped_column(String(32), nullable=False, default="ACCEPTED")
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)


class ExtractionDiagnosticModel(Base):
    __tablename__ = "extraction_diagnostics"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    run_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("atomization_runs.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    atom_id: Mapped[str | None] = mapped_column(String(255))
    block_id: Mapped[str | None] = mapped_column(String(255))
    level: Mapped[str] = mapped_column(String(32), nullable=False)
    code: Mapped[str] = mapped_column(String(64), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    extractor_id: Mapped[str | None] = mapped_column(String(64))
    meta: Mapped[str] = mapped_column(Text, nullable=False, default="{}")


class ExtractorRegistryModel(Base):
    __tablename__ = "extractor_registry"

    extractor_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    extractor_version: Mapped[str] = mapped_column(String(32), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    config: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    updated_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)


__all__ = [
    "AtomizationRunModel",
    "KnowledgeAtomModel",
    "KnowledgeAtomSourceModel",
    "KnowledgeAtomVersionModel",
    "AtomReviewQueueModel",
    "AtomReviewDecisionModel",
    "EvidenceNodeModel",
    "EvidenceEdgeModel",
    "ExtractionDiagnosticModel",
    "ExtractorRegistryModel",
]
