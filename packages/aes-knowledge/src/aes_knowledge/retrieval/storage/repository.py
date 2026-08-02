"""Persistence for the S7 retrieval subsystem."""

from __future__ import annotations

import json
from datetime import datetime
from typing import Any, Iterable

from sqlalchemy import delete, func, select

from aes_knowledge.retrieval.model.enums import (
    AuthorityLevel,
    DocumentType,
    IndexMemberStatus,
    IndexSnapshotStatus,
    QueryType,
)
from aes_knowledge.retrieval.model.types import (
    Citation,
    DocumentProjection,
    IndexSnapshotInfo,
    RelevanceLabel,
    RetrievalCase,
    RetrievalDataset,
    RetrievalMetrics,
    SearchResult,
)
from aes_knowledge.retrieval.util import stable_hash, stable_id
from aes_knowledge.retrieval.storage.models import (
    DenseIndexMetadataModel,
    RetrievalCaseModel,
    RetrievalConfigModel,
    RetrievalDatasetModel,
    RetrievalDiagnosticModel,
    RetrievalEvalRunModel,
    RetrievalMetricModel,
    RetrievalRelevanceLabelModel,
    SearchCitationModel,
    SearchDocumentModel,
    SearchDocumentSourceModel,
    SearchIndexMemberModel,
    SearchIndexSnapshotModel,
    SearchProjectionModel,
    SearchResultModel,
    SearchRunModel,
    SparseIndexMetadataModel,
)
from aes_storage.engine import StorageHandle


def _now() -> datetime:
    return datetime.now().astimezone().replace(tzinfo=None)


def _dumps(data: Any) -> str:
    return json.dumps(data, ensure_ascii=False, sort_keys=True)


def _loads(value: str | None, default: Any) -> Any:
    if not value:
        return default
    try:
        return json.loads(value)
    except json.JSONDecodeError:
        return default


def _doc_id(doc: DocumentProjection) -> str:
    return doc.document_id


class RetrievalRepository:
    """Read/write access for search indexes, runs, citations and evaluations."""

    def __init__(self, handle: StorageHandle) -> None:
        self.handle = handle

    # ---- documents -----------------------------------------------------
    def upsert_document(self, doc: DocumentProjection) -> bool:
        """Insert or replace a document projection; returns True when changed."""
        from aes_book.storage.models import SourceSnapshotModel

        existing = self.get_document(doc.document_id)
        changed = existing is None or existing["content_hash"] != doc.content_hash
        with self.handle.session() as session:
            row = session.get(SearchDocumentModel, doc.document_id)
            now = _now()
            if row is None:
                row = SearchDocumentModel(
                    id=doc.document_id,
                    document_type=doc.document_type.value,
                    entity_id=doc.entity_id,
                    entity_version=doc.entity_version,
                    title=doc.title,
                    body=doc.body,
                    summary=doc.summary,
                    keywords=_dumps(doc.keywords),
                    heading_path=doc.heading_path,
                    category=doc.category,
                    status=doc.status,
                    authority_level=doc.authority_level.value,
                    applies_to=doc.applies_to,
                    source_snapshot=doc.source_snapshot,
                    source_blocks=_dumps(doc.source_blocks),
                    evidence_level=doc.evidence_level,
                    language=doc.language,
                    citation_text=doc.citation_text,
                    projection_version=doc.projection_version,
                    content_hash=doc.content_hash,
                    meta=_dumps(doc.meta),
                    updated_at=now,
                )
                session.add(row)
            else:
                row.document_type = doc.document_type.value
                row.entity_id = doc.entity_id
                row.entity_version = doc.entity_version
                row.title = doc.title
                row.body = doc.body
                row.summary = doc.summary
                row.keywords = _dumps(doc.keywords)
                row.heading_path = doc.heading_path
                row.category = doc.category
                row.status = doc.status
                row.authority_level = doc.authority_level.value
                row.applies_to = doc.applies_to
                row.source_snapshot = doc.source_snapshot
                row.source_blocks = _dumps(doc.source_blocks)
                row.evidence_level = doc.evidence_level
                row.language = doc.language
                row.citation_text = doc.citation_text
                row.projection_version = doc.projection_version
                row.content_hash = doc.content_hash
                row.meta = _dumps(doc.meta)
                row.updated_at = now
            snapshot_valid = bool(doc.source_snapshot)
            if snapshot_valid:
                snapshot_row = session.get(SourceSnapshotModel, doc.source_snapshot)
                snapshot_valid = snapshot_row is not None
            session.execute(
                delete(SearchDocumentSourceModel).where(
                    SearchDocumentSourceModel.document_id == doc.document_id
                )
            )
            if snapshot_valid:
                for idx, block_id in enumerate(doc.source_blocks):
                    session.add(
                        SearchDocumentSourceModel(
                            id=stable_id(
                                "dss",
                                doc.document_id,
                                str(idx),
                                block_id,
                                length=16,
                            ),
                            document_id=doc.document_id,
                            source_block_id=block_id,
                            source_snapshot_id=doc.source_snapshot,
                            role="PRIMARY",
                            created_at=now,
                        )
                    )
        return changed

    def get_document(self, document_id: str) -> dict[str, Any] | None:
        with self.handle.session() as session:
            row = session.get(SearchDocumentModel, document_id)
            if row is None:
                return None
            return self._doc_row_to_dict(row)

    def get_documents(self, document_ids: Iterable[str]) -> dict[str, dict[str, Any]]:
        ids = list(document_ids)
        if not ids:
            return {}
        result: dict[str, dict[str, Any]] = {}
        with self.handle.session() as session:
            rows = session.scalars(
                select(SearchDocumentModel).where(SearchDocumentModel.id.in_(ids))
            ).all()
            for row in rows:
                result[row.id] = self._doc_row_to_dict(row)
        return result

    def list_documents(
        self,
        *,
        document_type: str | None = None,
        status: str | None = None,
    ) -> list[dict[str, Any]]:
        stmt = select(SearchDocumentModel)
        if document_type:
            stmt = stmt.where(SearchDocumentModel.document_type == document_type)
        if status:
            stmt = stmt.where(SearchDocumentModel.status == status)
        with self.handle.session() as session:
            rows = session.scalars(stmt.order_by(SearchDocumentModel.id)).all()
            return [self._doc_row_to_dict(row) for row in rows]

    def document_count(self) -> int:
        with self.handle.session() as session:
            return int(session.scalar(select(func.count(SearchDocumentModel.id))))

    def document_type_counts(self) -> dict[str, int]:
        with self.handle.session() as session:
            rows = session.execute(
                select(SearchDocumentModel.document_type, SearchDocumentModel.id)
            ).all()
        counts: dict[str, int] = {}
        for doc_type, _ in rows:
            counts[doc_type] = counts.get(doc_type, 0) + 1
        return counts

    @staticmethod
    def _doc_row_to_dict(row: SearchDocumentModel) -> dict[str, Any]:
        return {
            "document_id": row.id,
            "document_type": row.document_type,
            "entity_id": row.entity_id,
            "entity_version": row.entity_version,
            "title": row.title,
            "body": row.body,
            "summary": row.summary,
            "keywords": _loads(row.keywords, []),
            "heading_path": row.heading_path,
            "category": row.category,
            "status": row.status,
            "authority_level": row.authority_level,
            "applies_to": row.applies_to,
            "source_snapshot": row.source_snapshot,
            "source_blocks": _loads(row.source_blocks, []),
            "evidence_level": row.evidence_level,
            "language": row.language,
            "citation_text": row.citation_text,
            "projection_version": row.projection_version,
            "content_hash": row.content_hash,
            "meta": _loads(row.meta, {}),
            "updated_at": row.updated_at,
        }

    # ---- projection registry -------------------------------------------
    def register_projection(
        self, projection_version: str, document_type: str, template_hash: str, description: str
    ) -> None:
        with self.handle.session() as session:
            row = session.scalar(
                select(SearchProjectionModel).where(
                    SearchProjectionModel.projection_version == projection_version,
                    SearchProjectionModel.document_type == document_type,
                )
            )
            if row is None:
                session.add(
                    SearchProjectionModel(
                        id=f"sp-{projection_version}-{document_type}",
                        projection_version=projection_version,
                        document_type=document_type,
                        template_hash=template_hash,
                        description=description,
                        created_at=_now(),
                    )
                )

    # ---- snapshots ------------------------------------------------------
    def create_snapshot(self, info: IndexSnapshotInfo) -> None:
        with self.handle.session() as session:
            session.add(
                SearchIndexSnapshotModel(
                    id=info.snapshot_id,
                    status=info.status.value,
                    projection_version=info.projection_version,
                    tokenizer_version=info.tokenizer_version,
                    embedding_provider=info.embedding_provider,
                    embedding_model=info.embedding_model,
                    embedding_dimension=info.embedding_dimension,
                    vector_store_version=info.vector_store_version,
                    fusion_algorithm=info.fusion_algorithm,
                    fusion_version=info.fusion_version,
                    reranker_config=info.reranker_config,
                    document_count=info.document_count,
                    document_type_counts=_dumps(info.document_type_counts),
                    content_hash=info.content_hash,
                    incremental=info.incremental,
                    based_on_snapshot=info.based_on_snapshot,
                    diagnostics=_dumps(info.diagnostics),
                    created_at=info.created_at or _now(),
                )
            )

    def update_snapshot_status(
        self,
        snapshot_id: str,
        status: IndexSnapshotStatus,
        *,
        diagnostics: list[dict[str, Any]] | None = None,
        activated: bool = False,
    ) -> None:
        with self.handle.session() as session:
            row = session.get(SearchIndexSnapshotModel, snapshot_id)
            if row is None:
                return
            row.status = status.value
            if diagnostics is not None:
                row.diagnostics = _dumps(diagnostics)
            if activated:
                row.activated_at = _now()

    def get_snapshot(self, snapshot_id: str) -> dict[str, Any] | None:
        with self.handle.session() as session:
            row = session.get(SearchIndexSnapshotModel, snapshot_id)
            if row is None:
                return None
            return {
                "snapshot_id": row.id,
                "status": row.status,
                "projection_version": row.projection_version,
                "tokenizer_version": row.tokenizer_version,
                "embedding_provider": row.embedding_provider,
                "embedding_model": row.embedding_model,
                "embedding_dimension": row.embedding_dimension,
                "vector_store_version": row.vector_store_version,
                "fusion_algorithm": row.fusion_algorithm,
                "fusion_version": row.fusion_version,
                "reranker_config": row.reranker_config,
                "document_count": row.document_count,
                "document_type_counts": _loads(row.document_type_counts, {}),
                "content_hash": row.content_hash,
                "incremental": row.incremental,
                "based_on_snapshot": row.based_on_snapshot,
                "diagnostics": _loads(row.diagnostics, []),
                "created_at": row.created_at,
                "activated_at": row.activated_at,
            }

    def get_snapshot_by_hash(self, content_hash: str) -> dict[str, Any] | None:
        with self.handle.session() as session:
            row = session.scalar(
                select(SearchIndexSnapshotModel).where(
                    SearchIndexSnapshotModel.content_hash == content_hash
                )
            )
            return self.get_snapshot(row.id) if row else None

    def list_snapshots(self) -> list[dict[str, Any]]:
        with self.handle.session() as session:
            rows = session.scalars(
                select(SearchIndexSnapshotModel).order_by(
                    SearchIndexSnapshotModel.created_at.desc()
                )
            ).all()
            return [self.get_snapshot(row.id) for row in rows if row is not None]  # type: ignore[list-item]

    def latest_ready_snapshot(self) -> dict[str, Any] | None:
        with self.handle.session() as session:
            row = session.scalar(
                select(SearchIndexSnapshotModel)
                .where(SearchIndexSnapshotModel.status == IndexSnapshotStatus.READY.value)
                .order_by(SearchIndexSnapshotModel.created_at.desc())
            )
            return self.get_snapshot(row.id) if row else None

    def active_snapshot_id(self) -> str | None:
        with self.handle.session() as session:
            row = session.scalar(select(RetrievalConfigModel))
            return row.active_snapshot_id if row else None

    def get_config(self) -> dict[str, Any] | None:
        with self.handle.session() as session:
            row = session.scalar(select(RetrievalConfigModel))
            if row is None:
                return None
            return {
                "config_id": row.id,
                "active_snapshot_id": row.active_snapshot_id,
                "projection_version": row.projection_version,
                "tokenizer_version": row.tokenizer_version,
                "embedding_provider": row.embedding_provider,
                "embedding_model": row.embedding_model,
                "embedding_dimension": row.embedding_dimension,
                "vector_store_version": row.vector_store_version,
                "fusion_algorithm": row.fusion_algorithm,
                "fusion_version": row.fusion_version,
                "reranker_provider": row.reranker_provider,
                "reranker_model": row.reranker_model,
            }

    def upsert_config(self, config: dict[str, Any]) -> None:
        with self.handle.session() as session:
            row = session.scalar(select(RetrievalConfigModel))
            now = _now()
            if row is None:
                session.add(
                    RetrievalConfigModel(
                        id=config["config_id"],
                        active_snapshot_id=config.get("active_snapshot_id"),
                        projection_version=config["projection_version"],
                        tokenizer_version=config["tokenizer_version"],
                        embedding_provider=config.get("embedding_provider", ""),
                        embedding_model=config.get("embedding_model", ""),
                        embedding_dimension=config.get("embedding_dimension", 0),
                        vector_store_version=config.get("vector_store_version", ""),
                        fusion_algorithm=config.get("fusion_algorithm", "RRF"),
                        fusion_version=config.get("fusion_version", "rrf-v1"),
                        reranker_provider=config.get("reranker_provider", ""),
                        reranker_model=config.get("reranker_model", ""),
                        created_at=now,
                        updated_at=now,
                    )
                )
            else:
                row.active_snapshot_id = config.get("active_snapshot_id")
                row.projection_version = config["projection_version"]
                row.tokenizer_version = config["tokenizer_version"]
                row.embedding_provider = config.get("embedding_provider", "")
                row.embedding_model = config.get("embedding_model", "")
                row.embedding_dimension = config.get("embedding_dimension", 0)
                row.vector_store_version = config.get("vector_store_version", "")
                row.fusion_algorithm = config.get("fusion_algorithm", "RRF")
                row.fusion_version = config.get("fusion_version", "rrf-v1")
                row.reranker_provider = config.get("reranker_provider", "")
                row.reranker_model = config.get("reranker_model", "")
                row.updated_at = now

    def set_active_snapshot(self, snapshot_id: str | None) -> None:
        with self.handle.session() as session:
            row = session.scalar(select(RetrievalConfigModel))
            if row is not None:
                row.active_snapshot_id = snapshot_id
                row.updated_at = _now()

    # ---- members --------------------------------------------------------
    def replace_members(
        self,
        snapshot_id: str,
        members: list[tuple[str, str, IndexMemberStatus]],
    ) -> None:
        with self.handle.session() as session:
            session.execute(
                delete(SearchIndexMemberModel).where(
                    SearchIndexMemberModel.snapshot_id == snapshot_id
                )
            )
            now = _now()
            for idx, (document_id, content_hash, status) in enumerate(members):
                session.add(
                    SearchIndexMemberModel(
                        id=f"sim-{snapshot_id}-{idx}",
                        snapshot_id=snapshot_id,
                        document_id=document_id,
                        content_hash=content_hash,
                        status=status.value,
                        indexed_at=now,
                    )
                )

    def member_document_ids(self, snapshot_id: str) -> set[str]:
        with self.handle.session() as session:
            rows = session.execute(
                select(SearchIndexMemberModel.document_id).where(
                    SearchIndexMemberModel.snapshot_id == snapshot_id
                )
            ).all()
            return {row[0] for row in rows}

    def get_members(
        self, snapshot_id: str
    ) -> list[tuple[str, str, str]]:
        with self.handle.session() as session:
            rows = session.execute(
                select(
                    SearchIndexMemberModel.document_id,
                    SearchIndexMemberModel.content_hash,
                    SearchIndexMemberModel.status,
                ).where(SearchIndexMemberModel.snapshot_id == snapshot_id)
            ).all()
            return [(row[0], row[1], row[2]) for row in rows]

    def member_count(self, snapshot_id: str) -> int:
        with self.handle.session() as session:
            return int(
                session.scalar(
                    select(func.count(SearchIndexMemberModel.document_id)).where(
                        SearchIndexMemberModel.snapshot_id == snapshot_id
                    )
                )
            )

    # ---- sparse / dense metadata ----------------------------------------
    def register_sparse_index(
        self,
        snapshot_id: str,
        table_name: str,
        tokenizer_version: str,
        row_count: int,
        content_hash: str,
    ) -> None:
        with self.handle.session() as session:
            session.add(
                SparseIndexMetadataModel(
                    id=f"spi-{snapshot_id}-{table_name}",
                    snapshot_id=snapshot_id,
                    table_name=table_name,
                    tokenizer_version=tokenizer_version,
                    row_count=row_count,
                    content_hash=content_hash,
                    created_at=_now(),
                )
            )

    def get_sparse_index(self, snapshot_id: str) -> dict[str, Any] | None:
        with self.handle.session() as session:
            row = session.scalar(
                select(SparseIndexMetadataModel).where(
                    SparseIndexMetadataModel.snapshot_id == snapshot_id
                )
            )
            if row is None:
                return None
            return {
                "snapshot_id": row.snapshot_id,
                "table_name": row.table_name,
                "tokenizer_version": row.tokenizer_version,
                "row_count": row.row_count,
                "content_hash": row.content_hash,
            }

    def register_dense_index(
        self,
        snapshot_id: str,
        store_uri: str,
        store_backend: str,
        provider: str,
        model: str,
        dimension: int,
        row_count: int,
        content_hash: str,
    ) -> None:
        with self.handle.session() as session:
            existing = session.get(DenseIndexMetadataModel, f"di-{snapshot_id}")
            if existing is not None:
                existing.store_uri = store_uri
                existing.store_backend = store_backend
                existing.provider = provider
                existing.model = model
                existing.dimension = dimension
                existing.row_count = row_count
                existing.content_hash = content_hash
                existing.created_at = _now()
                return
            session.add(
                DenseIndexMetadataModel(
                    id=f"di-{snapshot_id}",
                    snapshot_id=snapshot_id,
                    store_uri=store_uri,
                    store_backend=store_backend,
                    provider=provider,
                    model=model,
                    dimension=dimension,
                    row_count=row_count,
                    content_hash=content_hash,
                    created_at=_now(),
                )
            )

    def get_dense_index(self, snapshot_id: str) -> dict[str, Any] | None:
        with self.handle.session() as session:
            row = session.scalar(
                select(DenseIndexMetadataModel).where(
                    DenseIndexMetadataModel.snapshot_id == snapshot_id
                )
            )
            if row is None:
                return None
            return {
                "snapshot_id": row.snapshot_id,
                "store_uri": row.store_uri,
                "store_backend": row.store_backend,
                "provider": row.provider,
                "model": row.model,
                "dimension": row.dimension,
                "row_count": row.row_count,
                "content_hash": row.content_hash,
            }

    # ---- search runs ----------------------------------------------------
    def create_search_run(
        self,
        run_id: str,
        query: str,
        normalized_query: str,
        query_type: QueryType,
        snapshot_id: str | None,
        config_id: str | None,
        top_k: int,
    ) -> None:
        with self.handle.session() as session:
            session.add(
                SearchRunModel(
                    id=run_id,
                    query=query,
                    normalized_query=normalized_query,
                    query_type=query_type.value,
                    index_snapshot_id=snapshot_id,
                    config_id=config_id,
                    top_k=top_k,
                    started_at=_now(),
                    status="RUNNING",
                )
            )

    def finish_search_run(
        self,
        run_id: str,
        *,
        latency_ms: float,
        counts: dict[str, int],
        diagnostics: list[dict[str, Any]],
        status: str = "COMPLETED",
    ) -> None:
        with self.handle.session() as session:
            row = session.get(SearchRunModel, run_id)
            if row is None:
                return
            row.completed_at = _now()
            row.latency_ms = latency_ms
            row.counts = _dumps(counts)
            row.diagnostics = _dumps(diagnostics)
            row.status = status

    def get_search_run(self, run_id: str) -> dict[str, Any] | None:
        with self.handle.session() as session:
            row = session.get(SearchRunModel, run_id)
            if row is None:
                return None
            return {
                "run_id": row.id,
                "query": row.query,
                "normalized_query": row.normalized_query,
                "query_type": row.query_type,
                "index_snapshot_id": row.index_snapshot_id,
                "config_id": row.config_id,
                "top_k": row.top_k,
                "started_at": row.started_at,
                "completed_at": row.completed_at,
                "latency_ms": row.latency_ms,
                "counts": _loads(row.counts, {}),
                "diagnostics": _loads(row.diagnostics, []),
                "status": row.status,
            }

    def save_result(self, run_id: str, result: SearchResult) -> None:
        with self.handle.session() as session:
            session.add(
                SearchResultModel(
                    id=f"sr-{run_id}-{result.rank}",
                    run_id=run_id,
                    rank=result.rank,
                    document_id=result.document_id,
                    document_type=result.document_type.value,
                    entity_id=result.entity_id,
                    entity_version=result.entity_version,
                    title=result.title,
                    heading_path=result.heading_path,
                    status=result.status,
                    authority_level=result.authority_level.value,
                    evidence_level=result.evidence_level,
                    relevance_score=result.relevance_score,
                    source=result.source.value,
                    group=result.group,
                    per_source_ranks=_dumps(result.per_source_ranks),
                    excerpt=result.excerpt,
                    created_at=_now(),
                )
            )

    def list_results(self, run_id: str) -> list[dict[str, Any]]:
        with self.handle.session() as session:
            rows = session.scalars(
                select(SearchResultModel)
                .where(SearchResultModel.run_id == run_id)
                .order_by(SearchResultModel.rank)
            ).all()
            return [
                {
                    "rank": row.rank,
                    "document_id": row.document_id,
                    "document_type": row.document_type,
                    "entity_id": row.entity_id,
                    "entity_version": row.entity_version,
                    "title": row.title,
                    "heading_path": row.heading_path,
                    "status": row.status,
                    "authority_level": row.authority_level,
                    "evidence_level": row.evidence_level,
                    "relevance_score": row.relevance_score,
                    "source": row.source,
                    "group": row.group,
                    "per_source_ranks": _loads(row.per_source_ranks, {}),
                    "excerpt": row.excerpt,
                }
                for row in rows
            ]

    def save_citation(self, run_id: str, result_rank: int, citation: Citation) -> None:
        with self.handle.session() as session:
            session.add(
                SearchCitationModel(
                    id=stable_id("cit", run_id, str(result_rank), length=16),
                    run_id=run_id,
                    result_id=f"sr-{run_id}-{result_rank}",
                    document_id=citation.document_id,
                    entity_id=citation.entity_id,
                    entity_version=citation.entity_version,
                    document_type=citation.document_type,
                    source_snapshot_id=citation.source_snapshot_id,
                    source_file=citation.source_file,
                    source_block_ids=_dumps(citation.source_block_ids),
                    source_locations=_dumps(citation.source_locations),
                    rule_id=citation.rule_id,
                    experiment_id=citation.experiment_id,
                    content_hash=citation.content_hash,
                    citation_text=citation.citation_text,
                    valid=citation.valid,
                    validation_reason=citation.validation_reason,
                    created_at=_now(),
                )
            )

    def citations_for_run(self, run_id: str) -> list[dict[str, Any]]:
        with self.handle.session() as session:
            rows = session.scalars(
                select(SearchCitationModel)
                .where(SearchCitationModel.run_id == run_id)
                .order_by(SearchCitationModel.result_id)
            ).all()
            return [
                {
                    "citation_id": row.id,
                    "result_id": row.result_id,
                    "document_id": row.document_id,
                    "entity_id": row.entity_id,
                    "entity_version": row.entity_version,
                    "document_type": row.document_type,
                    "source_snapshot_id": row.source_snapshot_id,
                    "source_file": row.source_file,
                    "source_block_ids": _loads(row.source_block_ids, []),
                    "source_locations": _loads(row.source_locations, []),
                    "rule_id": row.rule_id,
                    "experiment_id": row.experiment_id,
                    "content_hash": row.content_hash,
                    "citation_text": row.citation_text,
                    "valid": row.valid,
                    "validation_reason": row.validation_reason,
                }
                for row in rows
            ]

    # ---- evaluation datasets --------------------------------------------
    def save_dataset(self, dataset: RetrievalDataset) -> None:
        with self.handle.session() as session:
            existing = session.scalar(
                select(RetrievalDatasetModel).where(
                    RetrievalDatasetModel.dataset_id == dataset.dataset_id
                )
            )
            now = _now()
            if existing is None:
                existing = RetrievalDatasetModel(
                    id=f"ds-{dataset.dataset_id}",
                    dataset_id=dataset.dataset_id,
                    name=dataset.name,
                    version=dataset.version,
                    description=dataset.description,
                    source="",
                    created_at=now,
                )
                session.add(existing)
            else:
                existing.name = dataset.name
                existing.version = dataset.version
                existing.description = dataset.description
            session.flush()
            dataset_row_id = existing.id
            session.execute(
                delete(RetrievalCaseModel).where(
                    RetrievalCaseModel.dataset_id == dataset_row_id
                )
            )
            session.execute(
                delete(RetrievalRelevanceLabelModel).where(
                    RetrievalRelevanceLabelModel.dataset_id == dataset_row_id
                )
            )
            for idx, case in enumerate(dataset.cases):
                session.add(
                    RetrievalCaseModel(
                        id=f"rc-{dataset.dataset_id}-{idx}",
                        dataset_id=dataset_row_id,
                        case_id=case.case_id,
                        query=case.query,
                        query_type=case.query_type,
                        language=case.language,
                        filters=_dumps(case.filters),
                        expected_exact_ids=_dumps(case.expected_exact_ids),
                        relevant_documents=_dumps(case.relevant_documents),
                        relevance_grades=_dumps(case.relevance_grades),
                        forbidden_documents=_dumps(case.forbidden_documents),
                        expected_authority=case.expected_authority,
                        expected_citations=_dumps(case.expected_citations),
                        notes=case.notes,
                        source=case.source,
                        created_at=now,
                    )
                )
                for document_id in case.relevant_documents:
                    grade = case.relevance_grades.get(document_id, 1)
                    session.add(
                        RetrievalRelevanceLabelModel(
                            id=stable_id(
                                "rl",
                                dataset.dataset_id,
                                str(idx),
                                document_id,
                                length=16,
                            ),
                            dataset_id=dataset_row_id,
                            case_id=case.case_id,
                            document_id=document_id,
                            grade=int(grade),
                            forbidden=document_id in set(case.forbidden_documents),
                            created_at=now,
                        )
                    )

    def get_dataset(self, dataset_id: str) -> RetrievalDataset | None:
        with self.handle.session() as session:
            row = session.scalar(
                select(RetrievalDatasetModel).where(
                    RetrievalDatasetModel.dataset_id == dataset_id
                )
            )
            if row is None:
                return None
            case_rows = session.scalars(
                select(RetrievalCaseModel)
                .where(RetrievalCaseModel.dataset_id == row.id)
                .order_by(RetrievalCaseModel.id)
            ).all()
            label_rows = session.scalars(
                select(RetrievalRelevanceLabelModel).where(
                    RetrievalRelevanceLabelModel.dataset_id == row.id
                )
            ).all()
            labels: dict[tuple[str, str], list[RelevanceLabel]] = {}
            for label in label_rows:
                labels.setdefault((row.dataset_id, label.case_id), []).append(
                    RelevanceLabel(
                        dataset_id=row.dataset_id,
                        case_id=label.case_id,
                        document_id=label.document_id,
                        grade=label.grade,
                        forbidden=label.forbidden,
                    )
                )
            cases = [
                RetrievalCase(
                    case_id=case_row.case_id,
                    query=case_row.query,
                    query_type=case_row.query_type,
                    language=case_row.language,
                    filters=_loads(case_row.filters, {}),
                    expected_exact_ids=_loads(case_row.expected_exact_ids, []),
                    relevant_documents=_loads(case_row.relevant_documents, []),
                    relevance_grades=_loads(case_row.relevance_grades, {}),
                    forbidden_documents=_loads(case_row.forbidden_documents, []),
                    expected_authority=case_row.expected_authority,
                    expected_citations=_loads(case_row.expected_citations, []),
                    notes=case_row.notes,
                    source=case_row.source,
                )
                for case_row in case_rows
            ]
            return RetrievalDataset(
                dataset_id=row.dataset_id,
                name=row.name,
                version=row.version,
                description=row.description,
                cases=cases,
            )

    def list_datasets(self) -> list[dict[str, Any]]:
        with self.handle.session() as session:
            rows = session.scalars(
                select(RetrievalDatasetModel).order_by(RetrievalDatasetModel.dataset_id)
            ).all()
            return [
                {
                    "dataset_id": row.dataset_id,
                    "name": row.name,
                    "version": row.version,
                    "description": row.description,
                    "case_count": len(
                        session.scalars(
                            select(RetrievalCaseModel).where(
                                RetrievalCaseModel.dataset_id == row.id
                            )
                        ).all()
                    ),
                }
                for row in rows
            ]

    # ---- evaluation runs -------------------------------------------------
    def create_eval_run(
        self,
        eval_run_id: str,
        dataset_id: str,
        snapshot_id: str | None,
        top_k: int,
    ) -> None:
        with self.handle.session() as session:
            dataset = session.scalar(
                select(RetrievalDatasetModel).where(
                    RetrievalDatasetModel.dataset_id == dataset_id
                )
            )
            if dataset is None:
                raise ValueError(f"unknown dataset {dataset_id}")
            session.add(
                RetrievalEvalRunModel(
                    id=f"er-{eval_run_id}",
                    eval_run_id=eval_run_id,
                    dataset_id=dataset.id,
                    snapshot_id=snapshot_id,
                    top_k=top_k,
                    started_at=_now(),
                    status="RUNNING",
                )
            )

    def finish_eval_run(
        self, eval_run_id: str, *, status: str = "COMPLETED"
    ) -> None:
        with self.handle.session() as session:
            row = session.scalar(
                select(RetrievalEvalRunModel).where(
                    RetrievalEvalRunModel.eval_run_id == eval_run_id
                )
            )
            if row is not None:
                row.completed_at = _now()
                row.status = status

    def save_metrics(self, eval_run_id: str, metrics: RetrievalMetrics) -> None:
        with self.handle.session() as session:
            session.add(
                RetrievalMetricModel(
                    id=f"rm-{eval_run_id}-{metrics.config_name}",
                    eval_run_id=self._eval_row_id(session, eval_run_id),
                    config_name=metrics.config_name,
                    payload=_dumps(metrics.to_dict()),
                    created_at=_now(),
                )
            )

    def get_metrics(self, eval_run_id: str) -> dict[str, dict[str, Any]]:
        with self.handle.session() as session:
            rows = session.scalars(
                select(RetrievalMetricModel).where(
                    RetrievalMetricModel.eval_run_id
                    == self._eval_row_id(session, eval_run_id)
                )
            ).all()
            return {
                row.config_name: _loads(row.payload, {})
                for row in rows
            }

    def add_diagnostic(
        self,
        eval_run_id: str,
        *,
        case_id: str,
        config_name: str,
        level: str,
        message: str,
    ) -> None:
        with self.handle.session() as session:
            session.add(
                RetrievalDiagnosticModel(
                    id=stable_id(
                        "rd",
                        eval_run_id,
                        case_id,
                        config_name,
                        message,
                        length=16,
                    ),
                    eval_run_id=self._eval_row_id(session, eval_run_id),
                    case_id=case_id,
                    config_name=config_name,
                    level=level,
                    message=message,
                    created_at=_now(),
                )
            )

    def list_eval_runs(self) -> list[dict[str, Any]]:
        with self.handle.session() as session:
            rows = session.scalars(
                select(RetrievalEvalRunModel).order_by(
                    RetrievalEvalRunModel.started_at.desc()
                )
            ).all()
            return [
                {
                    "eval_run_id": row.eval_run_id,
                    "dataset_id": row.dataset_id,
                    "snapshot_id": row.snapshot_id,
                    "top_k": row.top_k,
                    "status": row.status,
                    "started_at": row.started_at,
                    "completed_at": row.completed_at,
                }
                for row in rows
            ]

    def get_eval_run(self, eval_run_id: str) -> dict[str, Any] | None:
        with self.handle.session() as session:
            row = session.scalar(
                select(RetrievalEvalRunModel).where(
                    RetrievalEvalRunModel.eval_run_id == eval_run_id
                )
            )
            if row is None:
                return None
            return {
                "eval_run_id": row.eval_run_id,
                "dataset_id": row.dataset_id,
                "snapshot_id": row.snapshot_id,
                "top_k": row.top_k,
                "status": row.status,
                "started_at": row.started_at,
                "completed_at": row.completed_at,
                "diagnostics": [
                    {
                        "case_id": d.case_id,
                        "config_name": d.config_name,
                        "level": d.level,
                        "message": d.message,
                    }
                    for d in session.scalars(
                        select(RetrievalDiagnosticModel).where(
                            RetrievalDiagnosticModel.eval_run_id == row.id
                        )
                    ).all()
                ],
            }

    @staticmethod
    def _eval_row_id(session: Any, eval_run_id: str) -> str:
        row = session.scalar(
            select(RetrievalEvalRunModel).where(
                RetrievalEvalRunModel.eval_run_id == eval_run_id
            )
        )
        if row is None:
            raise ValueError(f"unknown eval run {eval_run_id}")
        return row.id
