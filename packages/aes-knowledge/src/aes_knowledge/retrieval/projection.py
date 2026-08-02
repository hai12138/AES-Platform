"""Document projection: entities -> derived SearchDocuments."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any, Iterator

from aes_book.storage.compiler_repository import CompilerRepository
from aes_book.storage.repository import SourceRepository
from aes_knowledge.model import KnowledgeAtom, ReviewStatus
from aes_knowledge.retrieval.model.enums import (
    AuthorityLevel,
    DocumentType,
)
from aes_knowledge.retrieval.model.types import DocumentProjection
from aes_knowledge.retrieval.util import semantic_normalize, stable_hash
from aes_knowledge.retrieval.version import PROJECTION_VERSION
from aes_knowledge.storage.repository import KnowledgeRepository


class EntityProjector(ABC):
    """Yield document projections for one entity domain."""

    document_type: DocumentType

    @abstractmethod
    def project_all(self) -> Iterator[DocumentProjection]:
        """Yield projections for every eligible entity."""


def projection_content_hash(doc: DocumentProjection) -> str:
    """Stable hash over the semantic projection content (not raw row order)."""
    payload = "\x1f".join(
        [
            doc.document_id,
            doc.document_type.value,
            doc.entity_id,
            doc.entity_version,
            semantic_normalize(doc.title),
            semantic_normalize(doc.body),
            semantic_normalize(doc.summary),
            semantic_normalize(doc.heading_path),
            semantic_normalize(doc.applies_to),
            doc.category,
            doc.status,
            doc.authority_level.value,
            doc.source_snapshot,
            doc.projection_version,
            "\x1e".join(sorted(doc.source_blocks)),
            "\x1e".join(sorted(doc.keywords)),
        ]
    )
    return stable_hash(payload, length=64)


def build_projection(
    *,
    document_type: DocumentType,
    entity_id: str,
    entity_version: str,
    title: str,
    body: str,
    summary: str = "",
    keywords: list[str] | None = None,
    heading_path: str = "",
    category: str = "",
    status: str = "",
    authority_level: AuthorityLevel,
    applies_to: str = "",
    source_snapshot: str = "",
    source_blocks: list[str] | None = None,
    evidence_level: str = "",
    language: str = "",
    citation_text: str = "",
    meta: dict[str, Any] | None = None,
) -> DocumentProjection:
    document_id = f"doc:{document_type.value}:{entity_id}:{entity_version}"
    doc = DocumentProjection(
        document_id=document_id,
        document_type=document_type,
        entity_id=entity_id,
        entity_version=entity_version,
        title=title,
        body=body,
        summary=summary,
        keywords=list(keywords or []),
        heading_path=heading_path,
        category=category,
        status=status,
        authority_level=authority_level,
        applies_to=applies_to,
        source_snapshot=source_snapshot,
        source_blocks=list(source_blocks or []),
        evidence_level=evidence_level,
        language=language or "",
        citation_text=citation_text or "",
        projection_version=PROJECTION_VERSION,
        updated_at="",
        meta=meta or {},
    )
    object.__setattr__(doc, "content_hash", projection_content_hash(doc))
    return doc


class SourceBlockProjector(EntityProjector):
    """L0: immutable source blocks from accepted compile runs."""

    document_type = DocumentType.SOURCE_BLOCK

    def __init__(
        self,
        compiler_repository: CompilerRepository,
        *,
        run_ids: list[str] | None = None,
        source_repository: SourceRepository | None = None,
    ) -> None:
        self.compiler_repository = compiler_repository
        self.run_ids = run_ids
        self.source_repository = source_repository

    def project_all(self) -> Iterator[DocumentProjection]:
        if self.run_ids:
            run_ids = list(self.run_ids)
        elif self.source_repository is not None:
            run_ids = []
            for definition in self.source_repository.list_definitions():
                run = self.compiler_repository.latest_run_for_source(definition.source_id)
                if run is not None:
                    run_ids.append(run.run_id)
        else:
            run_ids = []
        seen: set[str] = set()
        for run_id in run_ids:
            blocks = self.compiler_repository.get_blocks_for_run(run_id)
            for block in blocks:
                if block.snapshot_block_id in seen:
                    continue
                seen.add(block.snapshot_block_id)
                yield build_projection(
                    document_type=DocumentType.SOURCE_BLOCK,
                    entity_id=block.snapshot_block_id,
                    entity_version="1",
                    title=" ".join(block.heading_path) or block.file_path,
                    body=block.raw_content,
                    summary=block.normalized_content[:400],
                    heading_path=" / ".join(block.heading_path),
                    category=block.block_type.value,
                    status="COMPILED",
                    authority_level=AuthorityLevel.L0_SOURCE_BLOCK,
                    source_snapshot=block.snapshot_id,
                    source_blocks=[block.snapshot_block_id],
                    language=block.language or "",
                    citation_text=block.raw_content[:300],
                    meta={
                        "file_path": block.file_path,
                        "start_line": block.start_line,
                        "end_line": block.end_line,
                        "logical_block_id": block.logical_block_id,
                    },
                )


class KnowledgeAtomProjector(EntityProjector):
    """L1/L2: knowledge atoms with review status preserved."""

    document_type = DocumentType.KNOWLEDGE_ATOM

    def __init__(
        self,
        knowledge_repository: KnowledgeRepository,
        *,
        statuses: list[str] | None = None,
    ) -> None:
        self.knowledge_repository = knowledge_repository
        self.statuses = statuses

    def project_all(self) -> Iterator[DocumentProjection]:
        atoms = self.knowledge_repository.list_atoms()
        for atom in atoms:
            if self.statuses and atom.review_status.value not in self.statuses:
                continue
            yield self._project_atom(atom)

    def _project_atom(self, atom: KnowledgeAtom) -> DocumentProjection:
        accepted = atom.review_status == ReviewStatus.ACCEPTED
        body_parts = [atom.statement]
        if atom.description:
            body_parts.append(atom.description)
        if atom.preconditions:
            body_parts.append("前置条件: " + "；".join(atom.preconditions))
        if atom.recommended_actions:
            body_parts.append("推荐做法: " + "；".join(atom.recommended_actions))
        if atom.prohibited_actions:
            body_parts.append("禁止行为: " + "；".join(atom.prohibited_actions))
        if atom.limitations:
            body_parts.append("限制: " + "；".join(atom.limitations))
        if atom.exceptions:
            body_parts.append("例外: " + "；".join(atom.exceptions))
        body = "\n".join(body_parts)
        source_blocks = [
            ref.source_block_id
            for ref in atom.source_blocks
            if getattr(ref, "source_block_id", None)
        ]
        if not source_blocks:
            sources = self.knowledge_repository.atom_sources(atom.knowledge_id)
            source_blocks = [
                str(source["source_block_id"])
                for source in sources
                if source.get("source_block_id")
            ]
        heading = f"{atom.atom_type.value} / {atom.title}"
        citation_text = (atom.statement or atom.title)[:300]
        return build_projection(
            document_type=DocumentType.KNOWLEDGE_ATOM,
            entity_id=atom.knowledge_id,
            entity_version=str(getattr(atom, "version", 1) or 1),
            title=atom.title,
            body=body,
            summary=atom.statement,
            keywords=[atom.atom_type.value, atom.title],
            heading_path=heading,
            category=atom.atom_type.value,
            status=atom.review_status.value,
            authority_level=(
                AuthorityLevel.L2_ATOM_ACCEPTED
                if accepted
                else AuthorityLevel.L1_ATOM_CANDIDATE
            ),
            applies_to="；".join(atom.applies_to),
            source_snapshot=str(atom.meta.get("snapshot_id", ""))
            or atom.source_compile_run
            or "",
            source_blocks=source_blocks,
            evidence_level="",
            language="",
            citation_text=citation_text,
            meta={
                "generation_method": atom.generation_method.value,
                "extractor_version": atom.extractor_version,
            },
        )
