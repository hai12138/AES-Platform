"""Hybrid retrieval service: exact + sparse + dense + fusion + reranking."""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any, Callable

from aes_core.providers import EmbeddingProvider, RerankerProvider
from aes_knowledge.retrieval.citation import CitationBuilder
from aes_knowledge.retrieval.errors import snapshot_not_found
from aes_knowledge.retrieval.filtering import (
    DEFAULT_EXCLUDED_STATUSES,
    FilterSpec,
    build_filter_spec,
    filter_documents,
)
from aes_knowledge.retrieval.fts5 import FtsIndexManager
from aes_knowledge.retrieval.fusion import fusion_rank_sources, rrf
from aes_knowledge.retrieval.model.enums import (
    AuthorityLevel,
    DocumentType,
    QueryType,
    ResultSource,
    RetrievalConfigName,
)
from aes_knowledge.retrieval.model.types import (
    Citation,
    QueryAnalysis,
    SearchResult,
)
from aes_knowledge.retrieval.query import QueryAnalyzer
from aes_knowledge.retrieval.reranker import RerankMeta, rerank_documents
from aes_knowledge.retrieval.storage.repository import RetrievalRepository
from aes_knowledge.retrieval.util import stable_hash
from aes_knowledge.retrieval.vector import VectorStore
from aes_knowledge.retrieval.version import (
    CITATION_VERSION,
    FUSION_VERSION,
    RETRIEVAL_VERSION,
)


@dataclass(frozen=True)
class SearchOptions:
    top_k: int = 10
    document_types: list[str] = field(default_factory=list)
    statuses: list[str] = field(default_factory=list)
    min_authority: int = 0
    max_authority: int = 8
    evidence_levels: list[str] = field(default_factory=list)
    rule_levels: list[str] = field(default_factory=list)
    profile: str = ""
    source_snapshot: str = ""
    release: str = ""
    language: str = ""
    include_candidates: bool = False
    include_deprecated: bool = False
    use_reranker: bool = True
    snapshot_id: str | None = None
    mode: str = "hybrid"  # exact-only | bm25-only | dense-only | hybrid | hybrid-rerank


class RetrievalService:
    """Deterministic search pipeline with immutable run recording."""

    def __init__(
        self,
        repository: RetrievalRepository,
        fts: FtsIndexManager,
        *,
        vector_store: VectorStore | None = None,
        embedding_provider: EmbeddingProvider | None = None,
        reranker_provider: RerankerProvider | None = None,
        block_lookup: Callable[[str], dict[str, Any] | None] | None = None,
    ) -> None:
        self.repository = repository
        self.fts = fts
        self.vector_store = vector_store
        self.embedding_provider = embedding_provider
        self.reranker_provider = reranker_provider
        self.citations = CitationBuilder(block_lookup or (lambda _block_id: None))
        self.analyzer = QueryAnalyzer()

    def search(
        self,
        query: str,
        *,
        options: SearchOptions | None = None,
        persist: bool = True,
    ) -> dict[str, Any]:
        started = time.perf_counter()
        options = options or SearchOptions()
        snapshot_id = self._resolve_snapshot(options)
        analysis = self.analyzer.analyze(
            query,
            user_filters={
                "document_types": options.document_types,
                "statuses": options.statuses,
                "profile": options.profile,
                "source_snapshot": options.source_snapshot,
                "release": options.release,
                "language": options.language,
            },
            include_candidates=options.include_candidates,
            include_deprecated=options.include_deprecated,
        )
        filter_spec = build_filter_spec(
            document_types=options.document_types or analysis.target_document_types or None,
            statuses=options.statuses or None,
            min_authority=options.min_authority,
            max_authority=options.max_authority,
            evidence_levels=options.evidence_levels or None,
            rule_levels=options.rule_levels or None,
            profile=options.profile,
            source_snapshot=options.source_snapshot,
            release=options.release,
            language=options.language,
            include_candidates=options.include_candidates,
            include_deprecated=options.include_deprecated,
        )

        diagnostics: list[dict[str, Any]] = []
        exact_docs: list[dict[str, Any]] = []
        if analysis.exact_identifiers:
            exact_docs = self._exact_lookup(analysis.exact_identifiers)
            exact_docs = filter_documents(exact_docs, filter_spec)

        sparse_docs: list[tuple[str, float]] = []
        dense_docs: list[tuple[str, float]] = []
        mode = options.mode
        if mode in ("bm25-only", "hybrid", "hybrid-rerank"):
            sparse_docs = self._sparse(snapshot_id, query, options.top_k * 4)
        if mode in ("dense-only", "hybrid", "hybrid-rerank"):
            dense_docs, dense_warning = self._dense(snapshot_id, query, options.top_k * 4)
            if dense_warning:
                diagnostics.append(
                    {"level": "WARN", "code": "DENSE_SKIPPED", "message": dense_warning}
                )

        fused: list[tuple[str, float, dict[str, int]]] = []
        if mode == "exact-only":
            fused = [
                (doc["document_id"], 1.0, {})
                for doc in exact_docs
            ]
        elif mode == "bm25-only":
            fused = [
                (doc_id, score, {"sparse": rank})
                for rank, (doc_id, score) in enumerate(sparse_docs, start=1)
            ]
        elif mode == "dense-only":
            fused = [
                (doc_id, score, {"dense": rank})
                for rank, (doc_id, score) in enumerate(dense_docs, start=1)
            ]
        else:
            lists = [sparse_docs]
            names = ["sparse"]
            if dense_docs:
                lists.append(dense_docs)
                names.append("dense")
            fused = []
            if lists and any(lists):
                for doc_id, score, ranks in rrf(lists):
                    fused.append((doc_id, score, fusion_rank_sources(ranks, source_names=names)))

        exact_ids = {doc["document_id"] for doc in exact_docs}
        regular = [
            (doc_id, score, ranks)
            for doc_id, score, ranks in fused
            if doc_id not in exact_ids
        ]
        ordered_ids = [doc["document_id"] for doc in exact_docs]
        ordered_ids += [doc_id for doc_id, _score, _ranks in regular]
        if not ordered_ids:
            # Fall back to whatever the fused list produced.
            ordered_ids = [doc_id for doc_id, _score, _ranks in fused]

        documents = self.repository.get_documents(ordered_ids)
        allowed = filter_documents(
            [documents[doc_id] for doc_id in ordered_ids if doc_id in documents],
            filter_spec,
        )
        allowed_ids = [doc["document_id"] for doc in allowed]

        result_docs: list[dict[str, Any]] = []
        for doc in exact_docs:
            if doc["document_id"] in allowed_ids:
                result_docs.append(doc)
        for doc_id in ordered_ids:
            if doc_id in {doc["document_id"] for doc in result_docs}:
                continue
            if doc_id in documents and doc_id in allowed_ids:
                result_docs.append(documents[doc_id])

        rerank_meta = RerankMeta()
        if (
            mode in ("hybrid", "hybrid-rerank")
            and options.use_reranker
            and self.reranker_provider is not None
        ):
            indices, rerank_meta = rerank_documents(
                self.reranker_provider,
                query,
                result_docs,
                top_k=options.top_k * 2,
            )
            if indices is not None:
                result_docs = [result_docs[index] for index in indices]

        results: list[SearchResult] = []
        for rank, doc in enumerate(result_docs[: options.top_k], start=1):
            exact = doc["document_id"] in exact_ids and mode != "exact-only"
            citation = self.citations.build(
                doc,
                index_snapshot_id=snapshot_id,
                rank=rank,
            )
            source = ResultSource.RERANKED if rerank_meta.applied else (
                ResultSource.EXACT
                if exact
                else ResultSource.FUSION
                if mode in ("hybrid", "hybrid-rerank")
                else ResultSource.SPARSE
                if mode == "bm25-only"
                else ResultSource.DENSE
            )
            results.append(
                SearchResult(
                    rank=rank,
                    document_id=doc["document_id"],
                    document_type=DocumentType(doc["document_type"]),
                    entity_id=doc["entity_id"],
                    entity_version=doc["entity_version"],
                    title=doc["title"],
                    heading_path=doc["heading_path"],
                    status=doc["status"],
                    authority_level=AuthorityLevel(doc["authority_level"]),
                    evidence_level=doc["evidence_level"],
                    relevance_score=self._score_for(doc["document_id"], fused, exact),
                    source=source,
                    group="exact" if exact else "regular",
                    per_source_ranks=self._ranks_for(doc["document_id"], fused),
                    citation=citation,
                    excerpt=(doc.get("citation_text") or doc.get("body", ""))[:240],
                    index_snapshot_id=snapshot_id,
                )
            )

        elapsed_ms = (time.perf_counter() - started) * 1000
        run_id = ""
        if persist:
            run_id = self._record_run(
                query,
                analysis,
                snapshot_id,
                options,
                results,
                elapsed_ms,
                diagnostics,
            )
        return {
            "run_id": run_id,
            "query": query,
            "analysis": analysis.to_dict(),
            "index_snapshot_id": snapshot_id,
            "results": [result.to_dict() for result in results],
            "counts": {
                "total": len(results),
                "exact": sum(1 for result in results if result.group == "exact"),
                "regular": sum(1 for result in results if result.group == "regular"),
            },
            "diagnostics": diagnostics,
            "embedding_used": bool(self.embedding_provider and dense_docs),
            "reranker_used": rerank_meta.applied,
            "reranker_fallback_reason": rerank_meta.fallback_reason,
            "latency_ms": round(elapsed_ms, 3),
            "mode": mode,
            "retrieval_version": RETRIEVAL_VERSION,
        }

    # ---- internals -------------------------------------------------------
    def _resolve_snapshot(self, options: SearchOptions) -> str:
        if options.snapshot_id:
            snapshot = self.repository.get_snapshot(options.snapshot_id)
            if snapshot is None:
                raise snapshot_not_found(f"unknown snapshot {options.snapshot_id}")
            return options.snapshot_id
        active = self.repository.active_snapshot_id()
        if active:
            return active
        latest = self.repository.latest_ready_snapshot()
        if latest is None:
            raise snapshot_not_found("no READY index snapshot; run `aes knowledge index` first")
        return latest["snapshot_id"]

    def _exact_lookup(self, identifiers: list[str]) -> list[dict[str, Any]]:
        normalized = {identifier.upper() for identifier in identifiers}
        found: list[dict[str, Any]] = []
        for doc in self.repository.list_documents():
            entity = str(doc.get("entity_id", "")).upper()
            if entity in normalized or str(doc.get("document_id", "")).upper() in normalized:
                found.append(doc)
        # Keep the highest entity version for exact matches.
        by_entity: dict[str, dict[str, Any]] = {}
        for doc in found:
            entity = doc["entity_id"]
            current = by_entity.get(entity)
            if current is None or doc.get("entity_version", "") >= current.get("entity_version", ""):
                by_entity[entity] = doc
        return list(by_entity.values())

    def _sparse(self, snapshot_id: str, query: str, limit: int) -> list[tuple[str, float]]:
        try:
            return self.fts.search(snapshot_id, query, limit=limit)
        except Exception:
            return []

    def _dense(
        self, snapshot_id: str, query: str, limit: int
    ) -> tuple[list[tuple[str, float]], str]:
        if self.vector_store is None or self.embedding_provider is None:
            return [], "dense retrieval unavailable"
        from aes_knowledge.retrieval.embedding import embed_query_vector

        vector, warning = embed_query_vector(self.embedding_provider, query)
        if vector is None:
            return [], warning or "query embedding failed"
        dense_meta = self.repository.get_dense_index(snapshot_id)
        if dense_meta is not None and len(vector) != int(dense_meta.get("dimension", 0)):
            return (
                [],
                f"query embedding dimension {len(vector)} != indexed dimension "
                f"{dense_meta.get('dimension')}; dense retrieval skipped",
            )
        try:
            return self.vector_store.query(snapshot_id, vector, top_k=limit), ""
        except Exception as exc:
            return [], f"vector query failed ({exc})"

    def _record_run(
        self,
        query: str,
        analysis: QueryAnalysis,
        snapshot_id: str,
        options: SearchOptions,
        results: list[SearchResult],
        latency_ms: float,
        diagnostics: list[dict[str, Any]],
    ) -> str:
        run_id = (
            "RUN-"
            + stable_hash(
                query,
                snapshot_id,
                str(options.top_k),
                options.mode,
                str(time.time_ns()),
                length=20,
            ).upper()
        )
        self.repository.create_search_run(
            run_id,
            query,
            analysis.normalized_query,
            analysis.query_type,
            snapshot_id,
            "retrieval-config-1",
            options.top_k,
        )
        for result in results:
            self.repository.save_result(run_id, result)
            if result.citation is not None:
                self.repository.save_citation(run_id, result.rank, result.citation)
        self.repository.finish_search_run(
            run_id,
            latency_ms=latency_ms,
            counts={
                "total": len(results),
                "exact": sum(1 for result in results if result.group == "exact"),
                "regular": sum(1 for result in results if result.group == "regular"),
            },
            diagnostics=diagnostics,
        )
        return run_id

    @staticmethod
    def _score_for(
        document_id: str,
        fused: list[tuple[str, float, dict[str, int]]],
        exact: bool,
    ) -> float:
        if exact:
            return 1.0
        for doc_id, score, _ranks in fused:
            if doc_id == document_id:
                return score
        return 0.0

    @staticmethod
    def _ranks_for(
        document_id: str,
        fused: list[tuple[str, float, dict[str, int]]],
    ) -> dict[str, int]:
        for doc_id, _score, ranks in fused:
            if doc_id == document_id:
                return ranks
        return {}


__all__ = ["RetrievalService", "SearchOptions"]
