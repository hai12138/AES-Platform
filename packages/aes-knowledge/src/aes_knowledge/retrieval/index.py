"""Index manager: snapshot lifecycle, incremental builds, activation/rollback."""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Iterable

from aes_core.providers import EmbeddingProvider

from aes_knowledge.retrieval.errors import (
    IndexBuildError,
    index_build_error,
    snapshot_not_found,
)
from aes_knowledge.retrieval.fts5 import FtsIndexManager
from aes_knowledge.retrieval.model.enums import (
    IndexMemberStatus,
    IndexSnapshotStatus,
)
from aes_knowledge.retrieval.model.types import (
    DocumentProjection,
    IndexSnapshotInfo,
)
from aes_knowledge.retrieval.projection import EntityProjector
from aes_knowledge.retrieval.storage.repository import RetrievalRepository
from aes_knowledge.retrieval.util import stable_hash
from aes_knowledge.retrieval.vector import VectorStore
from aes_knowledge.retrieval.version import (
    FUSION_VERSION,
    INDEX_VERSION,
    PROJECTION_VERSION,
    RETRIEVAL_VERSION,
    TOKENIZER_VERSION,
)


def _now() -> datetime:
    return datetime.now().astimezone().replace(tzinfo=None)


@dataclass(frozen=True)
class IndexBuildConfig:
    embedding_provider: str = ""
    embedding_model: str = ""
    embedding_dimension: int = 0
    vector_store_version: str = ""
    fusion_algorithm: str = "RRF"
    fusion_version: str = FUSION_VERSION
    reranker_config: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "embedding_provider": self.embedding_provider,
            "embedding_model": self.embedding_model,
            "embedding_dimension": self.embedding_dimension,
            "vector_store_version": self.vector_store_version,
            "fusion_algorithm": self.fusion_algorithm,
            "fusion_version": self.fusion_version,
            "reranker_config": self.reranker_config,
        }


class IndexManager:
    """Builds immutable retrieval snapshots; old READY snapshots survive."""

    def __init__(
        self,
        repository: RetrievalRepository,
        fts: FtsIndexManager,
        vector_store: VectorStore | None = None,
        embedding_provider: EmbeddingProvider | None = None,
        *,
        config: IndexBuildConfig | None = None,
        vector_store_root: str = "",
    ) -> None:
        self.repository = repository
        self.fts = fts
        self.vector_store = vector_store
        self.embedding_provider = embedding_provider
        self.config = config or IndexBuildConfig()
        self.vector_store_root = vector_store_root

    # ---- public API ------------------------------------------------------
    def build(
        self,
        projectors: Iterable[EntityProjector],
        *,
        incremental: bool = True,
        full_rebuild: bool = False,
    ) -> dict[str, Any]:
        started = time.perf_counter()
        diagnostics: list[dict[str, Any]] = []
        resolved_config = self._resolve_config(diagnostics)
        projections = self._collect_projections(projectors, diagnostics)
        projector_errors = [
            diagnostic
            for diagnostic in diagnostics
            if diagnostic.get("level") == "ERROR"
            and diagnostic.get("code") == "PROJECTOR_FAILED"
        ]
        if projector_errors:
            raise index_build_error(
                "; ".join(
                    str(diagnostic.get("message")) for diagnostic in projector_errors
                )
            )
        previous = self.repository.latest_ready_snapshot()
        if incremental and not full_rebuild and previous is not None:
            previous_members = {
                doc_id: content_hash
                for doc_id, content_hash, _status in self.repository.get_members(
                    previous["snapshot_id"]
                )
            }
        else:
            previous_members = {}

        changed: list[DocumentProjection] = []
        reused: list[str] = []
        for document_id in sorted(projections):
            projection = projections[document_id]
            previous_hash = previous_members.get(document_id)
            if previous_hash == projection.content_hash and not full_rebuild:
                reused.append(document_id)
            else:
                self.repository.upsert_document(projection)
                changed.append(projection)

        members = sorted(
            (projections[doc_id].document_id, projections[doc_id].content_hash)
            for doc_id in projections
        )
        material = "\x1f".join(
            [
                PROJECTION_VERSION,
                TOKENIZER_VERSION,
                resolved_config.embedding_provider,
                resolved_config.embedding_model,
                str(resolved_config.embedding_dimension),
                INDEX_VERSION,
                *[f"{doc_id}\x1d{content_hash}" for doc_id, content_hash in members],
            ]
        )
        content_hash = stable_hash(material, length=64)
        snapshot_id = "SNAP-" + content_hash[:12].upper()

        existing = self.repository.get_snapshot(snapshot_id)
        if existing is not None and existing["status"] == IndexSnapshotStatus.READY.value:
            elapsed = (time.perf_counter() - started) * 1000
            return self._report(snapshot_id, reused_count=len(members), elapsed_ms=elapsed)

        based_on = previous["snapshot_id"] if previous and incremental and not full_rebuild else None
        info = IndexSnapshotInfo(
            snapshot_id=snapshot_id,
            status=IndexSnapshotStatus.BUILDING,
            created_at=_now(),
            document_count=len(members),
            document_type_counts=self._type_counts(projections),
            projection_version=PROJECTION_VERSION,
            tokenizer_version=TOKENIZER_VERSION,
            embedding_provider=resolved_config.embedding_provider,
            embedding_model=resolved_config.embedding_model,
            embedding_dimension=resolved_config.embedding_dimension,
            vector_store_version=self.config.vector_store_version,
            fusion_algorithm=self.config.fusion_algorithm,
            fusion_version=self.config.fusion_version,
            reranker_config="{}",
            content_hash=content_hash,
            incremental=bool(based_on),
            based_on_snapshot=based_on,
            diagnostics=diagnostics,
        )
        self.repository.create_snapshot(info)
        try:
            self._build_sparse(snapshot_id, projections, diagnostics)
            dense_built = self._build_dense(
                snapshot_id,
                projections,
                changed,
                reused,
                previous,
                diagnostics,
                resolved_config,
            )
            issues = self._verify(
                snapshot_id,
                member_count=len(members),
                dense_built=dense_built,
                projections=projections,
            )
            if issues:
                raise index_build_error("; ".join(issues[:5]))
            self.repository.replace_members(
                snapshot_id,
                [
                    (document_id, content_hash, IndexMemberStatus.ACTIVE)
                    for document_id, content_hash in members
                ],
            )
            self.repository.update_snapshot_status(
                snapshot_id,
                IndexSnapshotStatus.READY,
                diagnostics=diagnostics,
                activated=True,
            )
            self._save_config(snapshot_id)
            elapsed = (time.perf_counter() - started) * 1000
            return self._report(
                snapshot_id,
                changed_count=len(changed),
                reused_count=len(reused),
                dense_built=dense_built,
                based_on=based_on,
                elapsed_ms=elapsed,
            )
        except Exception as exc:
            self._cleanup_failed(snapshot_id, exc, diagnostics)
            if isinstance(exc, IndexBuildError):
                raise
            raise index_build_error(f"index build failed: {exc}") from exc

    def activate(self, snapshot_id: str) -> dict[str, Any]:
        snapshot = self.repository.get_snapshot(snapshot_id)
        if snapshot is None:
            raise snapshot_not_found(f"unknown snapshot {snapshot_id}")
        if snapshot["status"] != IndexSnapshotStatus.READY.value:
            raise index_build_error(f"snapshot {snapshot_id} is not READY")
        self.repository.set_active_snapshot(snapshot_id)
        return {"snapshot_id": snapshot_id, "activated": True}

    def rollback(self) -> dict[str, Any]:
        active = self.repository.active_snapshot_id()
        snapshots = self.repository.list_snapshots()
        ready = [
            snapshot
            for snapshot in snapshots
            if snapshot["status"] == IndexSnapshotStatus.READY.value
            and snapshot["snapshot_id"] != active
        ]
        if not ready:
            raise index_build_error("no previous READY snapshot to roll back to")
        target = ready[0]
        self.repository.set_active_snapshot(target["snapshot_id"])
        return {"snapshot_id": target["snapshot_id"], "rolled_back_from": active}

    def index_validate(self, snapshot_id: str | None = None) -> dict[str, Any]:
        if snapshot_id is None:
            snapshot = self.repository.latest_ready_snapshot()
            if snapshot is None:
                return {"valid": False, "issues": ["no READY snapshot"]}
            snapshot_id = snapshot["snapshot_id"]
        snapshot = self.repository.get_snapshot(snapshot_id)
        if snapshot is None:
            return {"valid": False, "issues": [f"unknown snapshot {snapshot_id}"]}
        projections = {
            doc["document_id"]: doc
            for doc in self.repository.list_documents()
        }
        issues = self._verify(
            snapshot_id,
            member_count=snapshot["document_count"],
            dense_built=self.repository.get_dense_index(snapshot_id) is not None,
            projections=projections,
        )
        if not issues:
            issues = self._verify_membership(snapshot_id, snapshot["document_count"], projections)
        return {"snapshot_id": snapshot_id, "valid": not issues, "issues": issues}

    def status(self) -> dict[str, Any]:
        active = self.repository.active_snapshot_id()
        latest = self.repository.latest_ready_snapshot()
        return {
            "active_snapshot_id": active,
            "latest_ready_snapshot_id": latest["snapshot_id"] if latest else None,
            "document_count": self.repository.document_count(),
            "document_type_counts": self.repository.document_type_counts(),
            "config": self.repository.get_config(),
        }

    # ---- internals -------------------------------------------------------
    def _collect_projections(
        self,
        projectors: Iterable[EntityProjector],
        diagnostics: list[dict[str, Any]],
    ) -> dict[str, DocumentProjection]:
        projections: dict[str, DocumentProjection] = {}
        for projector in projectors:
            try:
                for projection in projector.project_all():
                    if not projection.title and not projection.body:
                        diagnostics.append(
                            {
                                "level": "WARN",
                                "code": "EMPTY_PROJECTION",
                                "message": f"empty projection {projection.document_id}",
                            }
                        )
                        continue
                    projections[projection.document_id] = projection
            except Exception as exc:
                diagnostics.append(
                    {
                        "level": "ERROR",
                        "code": "PROJECTOR_FAILED",
                        "message": f"{projector.__class__.__name__}: {exc}",
                    }
                )
        return projections

    def _build_sparse(
        self,
        snapshot_id: str,
        projections: dict[str, DocumentProjection],
        diagnostics: list[dict[str, Any]],
    ) -> None:
        table_name = self.fts.create_table(snapshot_id)
        for document_id in sorted(projections):
            self.fts.insert_document(snapshot_id, projections[document_id])
        row_count = self.fts.row_count(snapshot_id)
        self.repository.register_sparse_index(
            snapshot_id,
            table_name,
            TOKENIZER_VERSION,
            row_count,
            stable_hash(snapshot_id, TOKENIZER_VERSION, str(row_count), length=64),
        )

    def _build_dense(
        self,
        snapshot_id: str,
        projections: dict[str, DocumentProjection],
        changed: list[DocumentProjection],
        reused: list[str],
        previous: dict[str, Any] | None,
        diagnostics: list[dict[str, Any]],
        resolved_config: IndexBuildConfig,
    ) -> bool:
        if self.vector_store is None:
            return False
        from aes_knowledge.retrieval.embedding import embed_documents

        changed_sorted = sorted(changed, key=lambda p: p.document_id)
        texts = [f"{p.title}\n{p.body}" for p in changed_sorted]
        vectors, meta, warning = embed_documents(self.embedding_provider, texts)
        if vectors is None:
            diagnostics.append(
                {
                    "level": "WARN",
                    "code": "DENSE_SKIPPED",
                    "message": warning or "no embedding provider",
                }
            )
            return False
        rows = [
            {
                "id": projection.document_id,
                "vector": vector,
                "entity_type": projection.document_type.value,
            }
            for projection, vector in zip(changed_sorted, vectors)
        ]
        self.vector_store.create_snapshot(snapshot_id, rows)
        if previous is not None and reused:
            try:
                self.vector_store.copy_snapshot(
                    previous["snapshot_id"], snapshot_id, reused
                )
            except Exception as exc:
                diagnostics.append(
                    {
                        "level": "WARN",
                        "code": "VECTOR_COPY_FAILED",
                        "message": str(exc),
                    }
                )
        row_count = self.vector_store.row_count(snapshot_id)
        self.repository.register_dense_index(
            snapshot_id,
            store_uri=self.vector_store_root or self.vector_store.backend,
            store_backend=self.vector_store.backend,
            provider=meta.provider,
            model=meta.model,
            dimension=meta.dimension,
            row_count=row_count,
            content_hash=stable_hash(
                snapshot_id,
                meta.provider,
                meta.model,
                str(meta.dimension),
                str(row_count),
                length=64,
            ),
        )
        return True

    def _verify(
        self,
        snapshot_id: str,
        *,
        member_count: int,
        dense_built: bool,
        projections: dict[str, DocumentProjection],
    ) -> list[str]:
        issues: list[str] = []
        fts_rows = self.fts.row_count(snapshot_id)
        if fts_rows != member_count:
            issues.append(
                f"FTS row count {fts_rows} != member count {member_count}"
            )
        if dense_built and self.vector_store is not None:
            vector_rows = self.vector_store.row_count(snapshot_id)
            if vector_rows != member_count:
                issues.append(
                    f"vector row count {vector_rows} != member count {member_count}"
                )
        return issues

    def _verify_membership(
        self,
        snapshot_id: str,
        member_count: int,
        projections: dict[str, DocumentProjection],
    ) -> list[str]:
        members = self.repository.member_document_ids(snapshot_id)
        issues: list[str] = []
        if len(members) != member_count:
            issues.append(f"member rows {len(members)} != declared {member_count}")
        missing = [
            document_id
            for document_id in members
            if document_id not in projections
        ]
        if missing:
            issues.append(f"members missing projections: {missing[:5]}")
        return issues

    def _cleanup_failed(
        self,
        snapshot_id: str,
        exc: Exception,
        diagnostics: list[dict[str, Any]],
    ) -> None:
        diagnostics.append(
            {
                "level": "ERROR",
                "code": "BUILD_FAILED",
                "message": str(exc),
            }
        )
        try:
            self.fts.drop_table(snapshot_id)
        except Exception:
            pass
        if self.vector_store is not None:
            try:
                self.vector_store.drop_snapshot(snapshot_id)
            except Exception:
                pass
        self.repository.update_snapshot_status(
            snapshot_id,
            IndexSnapshotStatus.FAILED,
            diagnostics=diagnostics,
        )

    def _save_config(self, snapshot_id: str) -> None:
        self.repository.upsert_config(
            {
                "config_id": "retrieval-config-1",
                "active_snapshot_id": snapshot_id,
                "projection_version": PROJECTION_VERSION,
                "tokenizer_version": TOKENIZER_VERSION,
                "embedding_provider": self.config.embedding_provider,
                "embedding_model": self.config.embedding_model,
                "embedding_dimension": self.config.embedding_dimension,
                "vector_store_version": self.config.vector_store_version,
                "fusion_algorithm": self.config.fusion_algorithm,
                "fusion_version": self.config.fusion_version,
                "reranker_provider": self.config.reranker_config.get("provider", ""),
                "reranker_model": self.config.reranker_config.get("model", ""),
            }
        )

    @staticmethod
    def _type_counts(projections: dict[str, DocumentProjection]) -> dict[str, int]:
        counts: dict[str, int] = {}
        for projection in projections.values():
            key = projection.document_type.value
            counts[key] = counts.get(key, 0) + 1
        return counts

    def _resolve_config(self, diagnostics: list[dict[str, Any]]) -> IndexBuildConfig:
        from aes_knowledge.retrieval.embedding import resolve_embedding_meta

        meta = resolve_embedding_meta(self.embedding_provider)
        if meta is None and self.embedding_provider is not None:
            diagnostics.append(
                {
                    "level": "WARN",
                    "code": "EMBEDDING_UNAVAILABLE",
                    "message": "embedding provider probe failed; dense index disabled",
                }
            )
        if meta is None:
            return self.config
        return IndexBuildConfig(
            embedding_provider=meta.provider,
            embedding_model=meta.model,
            embedding_dimension=meta.dimension,
            vector_store_version=self.config.vector_store_version
            or (self.vector_store.backend if self.vector_store else ""),
            fusion_algorithm=self.config.fusion_algorithm,
            fusion_version=self.config.fusion_version,
            reranker_config=self.config.reranker_config,
        )

    def _report(
        self,
        snapshot_id: str,
        *,
        changed_count: int = 0,
        reused_count: int = 0,
        dense_built: bool = False,
        based_on: str | None = None,
        elapsed_ms: float = 0.0,
    ) -> dict[str, Any]:
        return {
            "snapshot_id": snapshot_id,
            "status": "READY",
            "document_count": self.repository.get_snapshot(snapshot_id)["document_count"],
            "document_type_counts": self.repository.get_snapshot(snapshot_id)["document_type_counts"],
            "changed_count": changed_count,
            "reused_count": reused_count,
            "incremental": based_on is not None,
            "based_on_snapshot": based_on,
            "dense_index": dense_built,
            "elapsed_ms": round(elapsed_ms, 3),
            "index_version": INDEX_VERSION,
            "retrieval_version": RETRIEVAL_VERSION,
        }
