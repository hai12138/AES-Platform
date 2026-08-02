"""Typed domain objects for the knowledge domain (S4)."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from aes_knowledge.model.enums import (
    EvidenceEdgeType,
    EvidenceNodeType,
    GenerationMethod,
    KnowledgeType,
    ReviewStatus,
    RunStatus,
    SourceRole,
)


def _sha256(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class BlockRef:
    """A structured Source Block reference (never free text)."""

    source_block_id: str
    source_compile_run: str
    source_snapshot: str
    source_file: str
    role: SourceRole
    span: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class ContextWindow:
    """Assembled context for one extraction (block + surroundings)."""

    primary_block: dict[str, Any]
    window_blocks: list[dict[str, Any]]
    title_path: list[str]
    document: dict[str, Any] | None
    context_version: str
    total_chars: int


@dataclass(frozen=True)
class AtomCandidate:
    atom_type: KnowledgeType
    title: str
    statement: str
    description: str = ""
    applies_to: list[str] = field(default_factory=list)
    preconditions: list[str] = field(default_factory=list)
    recommended_actions: list[str] = field(default_factory=list)
    prohibited_actions: list[str] = field(default_factory=list)
    limitations: list[str] = field(default_factory=list)
    exceptions: list[str] = field(default_factory=list)
    source_blocks: list[BlockRef] = field(default_factory=list)
    generation_method: GenerationMethod = GenerationMethod.DETERMINISTIC
    extractor_id: str = ""
    extractor_version: str = ""
    model_provider: str | None = None
    model_name: str | None = None
    model_version: str | None = None
    prompt_id: str | None = None
    prompt_version: str | None = None
    confidence: float = 0.0
    meta: dict[str, Any] = field(default_factory=dict)

    @property
    def content_hash(self) -> str:
        payload = "\x00".join(
            [
                self.atom_type.value,
                _semantic(self.title),
                _semantic(self.statement),
                _semantic(self.description),
                _semantic("\n".join(self.applies_to)),
                _semantic("\n".join(self.preconditions)),
                _semantic("\n".join(self.recommended_actions)),
                _semantic("\n".join(self.prohibited_actions)),
                _semantic("\n".join(self.limitations)),
                _semantic("\n".join(self.exceptions)),
            ]
        )
        return _sha256(payload)


@dataclass(frozen=True)
class KnowledgeAtom(AtomCandidate):
    knowledge_id: str = ""
    review_status: ReviewStatus = ReviewStatus.GENERATED
    review_reason: str | None = None
    supersedes: str | None = None
    source_compile_run: str | None = None
    created_at: datetime | None = None
    updated_at: datetime | None = None


@dataclass(frozen=True)
class EvidenceNode:
    node_id: str
    node_type: EvidenceNodeType
    ref_id: str
    source_id: str | None = None
    snapshot_id: str | None = None
    label: str = ""
    meta: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class EvidenceEdge:
    edge_id: str
    edge_type: EvidenceEdgeType
    from_node_id: str
    to_node_id: str
    confidence: float = 1.0
    creation_method: str = "deterministic"
    creator_version: str = ""
    evidence: dict[str, Any] = field(default_factory=dict)
    review_status: ReviewStatus = ReviewStatus.ACCEPTED


@dataclass(frozen=True)
class ReviewDecision:
    decision_id: str
    atom_id: str
    decision: str
    reviewer_type: str
    reviewer_id: str
    reason: str
    rule_id: str | None = None
    decided_at: datetime | None = None


@dataclass(frozen=True)
class AtomizationRun:
    run_id: str
    compile_run_id: str
    source_id: str
    snapshot_id: str
    status: RunStatus
    context_version: str
    extractor_version: str
    prompt_version: str
    input_hash: str
    output_hash: str | None
    started_at: datetime
    completed_at: datetime | None
    counts: dict[str, int]
    diagnostics: list[dict[str, Any]]
    incremental: bool
    based_on_run_id: str | None
    reused_atom_ids: list[str] = field(default_factory=list)


def _semantic(value: str) -> str:
    import unicodedata

    return unicodedata.normalize("NFC", value).strip().lower()
