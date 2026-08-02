"""Dataclasses for the retrieval subsystem."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from aes_knowledge.retrieval.model.enums import (
    AuthorityLevel,
    DocumentType,
    IndexSnapshotStatus,
    QueryType,
    ResultSource,
    RetrievalLanguage,
)


@dataclass(frozen=True)
class DocumentProjection:
    """Derived search document; never the system of record."""

    document_id: str
    document_type: DocumentType
    entity_id: str
    entity_version: str
    title: str
    body: str
    summary: str = ""
    keywords: list[str] = field(default_factory=list)
    heading_path: str = ""
    category: str = ""
    status: str = ""
    authority_level: AuthorityLevel = AuthorityLevel.L0_SOURCE_BLOCK
    applies_to: str = ""
    source_snapshot: str = ""
    source_blocks: list[str] = field(default_factory=list)
    evidence_level: str = ""
    language: str = ""
    content_hash: str = ""
    citation_text: str = ""
    projection_version: str = ""
    updated_at: str = ""
    meta: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        data = {
            "document_id": self.document_id,
            "document_type": self.document_type.value,
            "entity_id": self.entity_id,
            "entity_version": self.entity_version,
            "title": self.title,
            "body": self.body,
            "summary": self.summary,
            "keywords": self.keywords,
            "heading_path": self.heading_path,
            "category": self.category,
            "status": self.status,
            "authority_level": self.authority_level.value,
            "applies_to": self.applies_to,
            "source_snapshot": self.source_snapshot,
            "source_blocks": self.source_blocks,
            "evidence_level": self.evidence_level,
            "language": self.language,
            "content_hash": self.content_hash,
            "citation_text": self.citation_text,
            "projection_version": self.projection_version,
            "updated_at": self.updated_at,
            "meta": self.meta,
        }
        return data

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "DocumentProjection":
        return cls(
            document_id=data["document_id"],
            document_type=DocumentType(data["document_type"]),
            entity_id=data["entity_id"],
            entity_version=data["entity_version"],
            title=data.get("title", ""),
            body=data.get("body", ""),
            summary=data.get("summary", ""),
            keywords=list(data.get("keywords", [])),
            heading_path=data.get("heading_path", ""),
            category=data.get("category", ""),
            status=data.get("status", ""),
            authority_level=AuthorityLevel(data.get("authority_level", "L0")),
            applies_to=data.get("applies_to", ""),
            source_snapshot=data.get("source_snapshot", ""),
            source_blocks=list(data.get("source_blocks", [])),
            evidence_level=data.get("evidence_level", ""),
            language=data.get("language", ""),
            content_hash=data.get("content_hash", ""),
            citation_text=data.get("citation_text", ""),
            projection_version=data.get("projection_version", ""),
            updated_at=data.get("updated_at", ""),
            meta=data.get("meta", {}),
        )


@dataclass(frozen=True)
class QueryAnalysis:
    query_type: QueryType
    normalized_query: str
    exact_identifiers: list[str] = field(default_factory=list)
    keywords: list[str] = field(default_factory=list)
    filters: dict[str, Any] = field(default_factory=dict)
    target_document_types: list[str] = field(default_factory=list)
    authority_requirement: str = ""
    language: RetrievalLanguage = RetrievalLanguage.UNKNOWN
    include_candidates: bool = False
    include_deprecated: bool = False

    def to_dict(self) -> dict[str, Any]:
        data = {
            "query_type": self.query_type.value,
            "normalized_query": self.normalized_query,
            "exact_identifiers": self.exact_identifiers,
            "keywords": self.keywords,
            "filters": self.filters,
            "target_document_types": self.target_document_types,
            "authority_requirement": self.authority_requirement,
            "language": self.language.value,
            "include_candidates": self.include_candidates,
            "include_deprecated": self.include_deprecated,
        }
        return data


@dataclass(frozen=True)
class Citation:
    citation_id: str
    document_id: str
    entity_id: str
    entity_version: str
    document_type: str
    source_snapshot_id: str
    source_file: str
    source_block_ids: list[str] = field(default_factory=list)
    source_locations: list[dict[str, Any]] = field(default_factory=list)
    rule_id: str = ""
    experiment_id: str = ""
    content_hash: str = ""
    citation_text: str = ""
    valid: bool = False
    validation_reason: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "citation_id": self.citation_id,
            "document_id": self.document_id,
            "entity_id": self.entity_id,
            "entity_version": self.entity_version,
            "document_type": self.document_type,
            "source_snapshot_id": self.source_snapshot_id,
            "source_file": self.source_file,
            "source_block_ids": self.source_block_ids,
            "source_locations": self.source_locations,
            "rule_id": self.rule_id,
            "experiment_id": self.experiment_id,
            "content_hash": self.content_hash,
            "citation_text": self.citation_text,
            "valid": self.valid,
            "validation_reason": self.validation_reason,
        }


@dataclass(frozen=True)
class SearchResult:
    rank: int
    document_id: str
    document_type: DocumentType
    entity_id: str
    entity_version: str
    title: str
    heading_path: str = ""
    status: str = ""
    authority_level: AuthorityLevel = AuthorityLevel.L0_SOURCE_BLOCK
    evidence_level: str = ""
    relevance_score: float = 0.0
    source: ResultSource = ResultSource.FUSION
    group: str = "regular"
    per_source_ranks: dict[str, int] = field(default_factory=dict)
    citation: Citation | None = None
    excerpt: str = ""
    index_snapshot_id: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "rank": self.rank,
            "document_id": self.document_id,
            "document_type": self.document_type.value,
            "entity_id": self.entity_id,
            "entity_version": self.entity_version,
            "title": self.title,
            "heading_path": self.heading_path,
            "status": self.status,
            "authority_level": self.authority_level.value,
            "evidence_level": self.evidence_level,
            "relevance_score": round(self.relevance_score, 6),
            "source": self.source.value,
            "group": self.group,
            "per_source_ranks": self.per_source_ranks,
            "citation": self.citation.to_dict() if self.citation else None,
            "excerpt": self.excerpt,
            "index_snapshot_id": self.index_snapshot_id,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "SearchResult":
        citation = None
        raw_citation = data.get("citation")
        if isinstance(raw_citation, dict):
            citation = Citation(
                citation_id=raw_citation.get("citation_id", ""),
                document_id=raw_citation.get("document_id", ""),
                entity_id=raw_citation.get("entity_id", ""),
                entity_version=raw_citation.get("entity_version", ""),
                document_type=raw_citation.get("document_type", ""),
                source_snapshot_id=raw_citation.get("source_snapshot_id", ""),
                source_file=raw_citation.get("source_file", ""),
                source_block_ids=list(raw_citation.get("source_block_ids", [])),
                source_locations=list(raw_citation.get("source_locations", [])),
                rule_id=raw_citation.get("rule_id", ""),
                experiment_id=raw_citation.get("experiment_id", ""),
                content_hash=raw_citation.get("content_hash", ""),
                citation_text=raw_citation.get("citation_text", ""),
                valid=bool(raw_citation.get("valid", False)),
                validation_reason=raw_citation.get("validation_reason", ""),
            )
        return cls(
            rank=int(data.get("rank", 0)),
            document_id=data.get("document_id", ""),
            document_type=DocumentType(data.get("document_type", "SOURCE_BLOCK")),
            entity_id=data.get("entity_id", ""),
            entity_version=data.get("entity_version", ""),
            title=data.get("title", ""),
            heading_path=data.get("heading_path", ""),
            status=data.get("status", ""),
            authority_level=AuthorityLevel(data.get("authority_level", "L0")),
            evidence_level=data.get("evidence_level", ""),
            relevance_score=float(data.get("relevance_score", 0.0)),
            source=ResultSource(data.get("source", "fusion")),
            group=data.get("group", "regular"),
            per_source_ranks=dict(data.get("per_source_ranks", {})),
            citation=citation,
            excerpt=data.get("excerpt", ""),
            index_snapshot_id=data.get("index_snapshot_id", ""),
        )


@dataclass(frozen=True)
class ContextPackage:
    task: str
    budget_tokens: int
    used_tokens: int
    sections: list[dict[str, Any]] = field(default_factory=list)
    results: list[SearchResult] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "task": self.task,
            "budget_tokens": self.budget_tokens,
            "used_tokens": self.used_tokens,
            "sections": self.sections,
            "results": [r.to_dict() for r in self.results],
        }


@dataclass(frozen=True)
class IndexSnapshotInfo:
    snapshot_id: str
    status: IndexSnapshotStatus
    created_at: datetime | None
    document_count: int
    document_type_counts: dict[str, int]
    projection_version: str
    tokenizer_version: str
    embedding_provider: str
    embedding_model: str
    embedding_dimension: int
    vector_store_version: str
    fusion_algorithm: str
    fusion_version: str
    reranker_config: str
    content_hash: str
    incremental: bool = False
    based_on_snapshot: str | None = None
    diagnostics: list[dict[str, Any]] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "snapshot_id": self.snapshot_id,
            "status": self.status.value,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "document_count": self.document_count,
            "document_type_counts": self.document_type_counts,
            "projection_version": self.projection_version,
            "tokenizer_version": self.tokenizer_version,
            "embedding_provider": self.embedding_provider,
            "embedding_model": self.embedding_model,
            "embedding_dimension": self.embedding_dimension,
            "vector_store_version": self.vector_store_version,
            "fusion_algorithm": self.fusion_algorithm,
            "fusion_version": self.fusion_version,
            "reranker_config": self.reranker_config,
            "content_hash": self.content_hash,
            "incremental": self.incremental,
            "based_on_snapshot": self.based_on_snapshot,
            "diagnostics": self.diagnostics,
        }


@dataclass(frozen=True)
class RetrievalConfig:
    config_id: str
    projection_version: str
    tokenizer_version: str
    embedding_provider: str = ""
    embedding_model: str = ""
    embedding_dimension: int = 0
    vector_store_version: str = ""
    fusion_algorithm: str = "RRF"
    fusion_version: str = "rrf-v1"
    reranker_provider: str = ""
    reranker_model: str = ""
    active_snapshot_id: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "config_id": self.config_id,
            "projection_version": self.projection_version,
            "tokenizer_version": self.tokenizer_version,
            "embedding_provider": self.embedding_provider,
            "embedding_model": self.embedding_model,
            "embedding_dimension": self.embedding_dimension,
            "vector_store_version": self.vector_store_version,
            "fusion_algorithm": self.fusion_algorithm,
            "fusion_version": self.fusion_version,
            "reranker_provider": self.reranker_provider,
            "reranker_model": self.reranker_model,
            "active_snapshot_id": self.active_snapshot_id,
        }


@dataclass(frozen=True)
class RetrievalDataset:
    dataset_id: str
    name: str
    version: str
    description: str = ""
    cases: list["RetrievalCase"] = field(default_factory=list)


@dataclass(frozen=True)
class RetrievalCase:
    case_id: str
    query: str
    query_type: str = ""
    language: str = ""
    filters: dict[str, Any] = field(default_factory=dict)
    expected_exact_ids: list[str] = field(default_factory=list)
    relevant_documents: list[str] = field(default_factory=list)
    relevance_grades: dict[str, int] = field(default_factory=dict)
    forbidden_documents: list[str] = field(default_factory=list)
    expected_authority: str = ""
    expected_citations: list[str] = field(default_factory=list)
    notes: str = ""
    source: str = ""


@dataclass(frozen=True)
class RelevanceLabel:
    dataset_id: str
    case_id: str
    document_id: str
    grade: int
    forbidden: bool = False


@dataclass(frozen=True)
class RetrievalMetrics:
    config_name: str
    dataset_id: str
    snapshot_id: str
    top_k: int
    recall_at_k: float = 0.0
    precision_at_k: float = 0.0
    mrr: float = 0.0
    ndcg_at_k: float = 0.0
    hit_rate: float = 0.0
    exact_lookup_accuracy: float = 0.0
    filter_accuracy: float = 0.0
    authority_ranking_accuracy: float = 0.0
    citation_accuracy: float = 0.0
    citation_completeness: float = 0.0
    no_answer_accuracy: float = 0.0
    forbidden_leakage: int = 0
    p50_latency_ms: float = 0.0
    p95_latency_ms: float = 0.0
    total_latency_ms: float = 0.0

    def to_dict(self) -> dict[str, Any]:
        return {
            "config_name": self.config_name,
            "dataset_id": self.dataset_id,
            "snapshot_id": self.snapshot_id,
            "top_k": self.top_k,
            "recall_at_k": round(self.recall_at_k, 6),
            "precision_at_k": round(self.precision_at_k, 6),
            "mrr": round(self.mrr, 6),
            "ndcg_at_k": round(self.ndcg_at_k, 6),
            "hit_rate": round(self.hit_rate, 6),
            "exact_lookup_accuracy": round(self.exact_lookup_accuracy, 6),
            "filter_accuracy": round(self.filter_accuracy, 6),
            "authority_ranking_accuracy": round(self.authority_ranking_accuracy, 6),
            "citation_accuracy": round(self.citation_accuracy, 6),
            "citation_completeness": round(self.citation_completeness, 6),
            "no_answer_accuracy": round(self.no_answer_accuracy, 6),
            "forbidden_leakage": self.forbidden_leakage,
            "p50_latency_ms": round(self.p50_latency_ms, 3),
            "p95_latency_ms": round(self.p95_latency_ms, 3),
            "total_latency_ms": round(self.total_latency_ms, 3),
        }
