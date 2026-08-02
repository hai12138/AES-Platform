"""Atomizer pipeline: blocks -> candidates -> atoms -> review -> evidence graph."""

from __future__ import annotations

import hashlib
import json
import re
import uuid
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from aes_knowledge.context import BlockIndex, ContextAssembler, is_extractable
from aes_knowledge.dedup import DedupKind, dedup_candidate
from aes_knowledge.evidence.graph import EvidenceGraph
from aes_knowledge.extractors import ExtractorRegistry, all_deterministic_extractors
from aes_knowledge.extractors.model import ModelAssistedExtractor
from aes_knowledge.model import (
    AtomCandidate,
    AtomizationRun,
    EvidenceEdge,
    EvidenceEdgeType,
    EvidenceNode,
    EvidenceNodeType,
    GenerationMethod,
    KnowledgeAtom,
    KnowledgeType,
    ReviewDecision,
    ReviewStatus,
    ReviewerType,
    RunStatus,
)
from aes_knowledge.review import initial_review_status
from aes_knowledge.storage.repository import KnowledgeRepository
from aes_knowledge.version import CONTEXT_VERSION, EXTRACTOR_VERSION, PROMPT_VERSION
from aes_book.storage.compiler_repository import CompilerRepository
from aes_book.storage.repository import SourceRepository
from aes_core.errors import ErrorCode, SourceError

KNOWLEDGE_ID_SLUG_RE = re.compile(r"[^a-z0-9]+")


@dataclass(frozen=True)
class AtomizationResult:
    run: AtomizationRun
    atoms: list[KnowledgeAtom]
    diagnostics: list[dict[str, Any]]

    def to_dict(self) -> dict[str, Any]:
        return {
            "run_id": self.run.run_id,
            "compile_run_id": self.run.compile_run_id,
            "status": self.run.status.value,
            "output_hash": self.run.output_hash,
            "counts": self.run.counts,
            "reused_atom_ids": self.run.reused_atom_ids,
            "diagnostics": self.run.diagnostics,
        }


class AtomizerError(SourceError):
    pass


def knowledge_id(snapshot_id: str, content_hash: str) -> str:
    slug = KNOWLEDGE_ID_SLUG_RE.sub("-", snapshot_id.lower()).strip("-")
    return f"KA-{slug}-{content_hash[:12]}"


class KnowledgeAtomizer:
    def __init__(
        self,
        compiler_repository: CompilerRepository,
        knowledge_repository: KnowledgeRepository,
        source_repository: SourceRepository,
        *,
        model_extractor: ModelAssistedExtractor | None = None,
        auto_accept: bool = True,
    ) -> None:
        self.compiler_repository = compiler_repository
        self.knowledge_repository = knowledge_repository
        self.source_repository = source_repository
        self.model_extractor = model_extractor
        self.auto_accept = auto_accept
        self.context = ContextAssembler()
        registry = ExtractorRegistry()
        for extractor in all_deterministic_extractors():
            registry.register(extractor)
        self.registry = registry
        self.graph = EvidenceGraph(knowledge_repository)

    # ------------------------------------------------------------ run
    def atomize(
        self,
        compile_run_id: str,
        *,
        incremental: bool = True,
        full_rebuild: bool = False,
    ) -> AtomizationResult:
        compile_run = self.compiler_repository.get_run(compile_run_id)
        if compile_run is None:
            raise AtomizerError(ErrorCode.COMPILE_NOT_FOUND, f"unknown compile run {compile_run_id}")
        if not compile_run.usable:
            raise AtomizerError(
                ErrorCode.COMPILE_INVALID,
                f"compile run {compile_run_id} is not usable (status {compile_run.status.value})",
            )

        existing = self.knowledge_repository.get_run_by_compile_input(
            compile_run_id, CONTEXT_VERSION, EXTRACTOR_VERSION, PROMPT_VERSION
        )
        if not full_rebuild and existing is not None and existing.status in (
            RunStatus.COMPLETED,
            RunStatus.PARTIAL,
        ):
            return self._result_from_run(existing)
        if full_rebuild and existing is not None:
            self.knowledge_repository.delete_run(existing.run_id)

        run_id = uuid.uuid4().hex
        started = _utcnow()
        input_hash = _sha256(
            f"{compile_run.output_hash or compile_run.input_hash}|{CONTEXT_VERSION}|"
            f"{EXTRACTOR_VERSION}|{PROMPT_VERSION}"
        )
        run = AtomizationRun(
            run_id=run_id,
            compile_run_id=compile_run_id,
            source_id=compile_run.source_id,
            snapshot_id=compile_run.snapshot_id,
            status=RunStatus.RUNNING,
            context_version=CONTEXT_VERSION,
            extractor_version=EXTRACTOR_VERSION,
            prompt_version=PROMPT_VERSION,
            input_hash=input_hash,
            output_hash=None,
            started_at=started,
            completed_at=None,
            counts={},
            diagnostics=[],
            incremental=False,
            based_on_run_id=None,
        )
        self.knowledge_repository.create_run(run)

        previous_run = None
        if incremental and not full_rebuild:
            previous_compile = self.compiler_repository.latest_run_before_snapshot(
                compile_run.source_id, compile_run.snapshot_id
            )
            if previous_compile is not None:
                previous_run = self.knowledge_repository.latest_run_for_compile_run(
                    previous_compile.run_id
                )
            if previous_run is not None:
                run = AtomizationRun(
                    **{
                        **run.__dict__,
                        "incremental": True,
                        "based_on_run_id": previous_run.run_id,
                    }
                )

        try:
            result = self._run_pipeline(run, previous_run)
            return result
        except Exception as exc:  # noqa: BLE001 - structured failure
            error = {"error_code": "atomization.failed", "message": str(exc)}
            self.knowledge_repository.update_run(
                run_id,
                status=RunStatus.FAILED,
                completed_at=_utcnow(),
                output_hash=None,
                counts={"created": 0, "reused": 0},
                diagnostics=[error],
            )
            raise

    def _run_pipeline(
        self,
        run: AtomizationRun,
        previous_run: AtomizationRun | None,
    ) -> AtomizationResult:
        compile_run = self.compiler_repository.get_run(run.compile_run_id)
        blocks = self.compiler_repository.get_blocks_for_run(run.compile_run_id)
        documents = self.compiler_repository.get_documents(run.compile_run_id)
        block_dicts = [_block_dict(block, run.compile_run_id) for block in blocks]
        document_dicts = [_document_dict(doc) for doc in documents]
        index = BlockIndex.build(block_dicts, document_dicts)

        previous_atoms: list[KnowledgeAtom] = []
        previous_block_hashes: dict[str, str] = {}
        previous_logical_to_block: dict[str, str] = {}
        if previous_run is not None:
            previous_atoms = self.knowledge_repository.list_atoms()
            previous_blocks = self.compiler_repository.get_blocks_for_run(
                previous_run.compile_run_id
            )
            for block in previous_blocks:
                if block.logical_block_id:
                    previous_block_hashes[block.logical_block_id] = block.content_hash
                    previous_logical_to_block[block.logical_block_id] = block.snapshot_block_id

        created: list[KnowledgeAtom] = []
        reused_ids: list[str] = []
        diagnostics: list[dict[str, Any]] = []
        counts: dict[str, int] = {
            "blocks": len(block_dicts),
            "extractable": 0,
            "candidates": 0,
            "created": 0,
            "reused": 0,
            "duplicates": 0,
            "accepted": 0,
            "review_required": 0,
            "rejected": 0,
        }

        self._register_extractors()
        self._ensure_source_nodes(compile_run, documents, block_dicts)

        for document in documents:
            if document.status.value != "COMPILED":
                continue
            if document.file_class.value == "TRANSLATION":
                continue  # translations are not merged into zh authority atoms
            for block in index.by_document.get(document.document_id, []):
                if not is_extractable(block):
                    continue
                counts["extractable"] += 1
                logical_id = block.get("logical_block_id")
                unchanged = (
                    logical_id in previous_block_hashes
                    and previous_block_hashes[logical_id] == block.get("content_hash")
                )
                if unchanged and previous_run is not None:
                    reused = self._reuse_for_block(
                        block, previous_atoms, previous_logical_to_block
                    )
                    for atom_id in reused:
                        if atom_id not in reused_ids:
                            reused_ids.append(atom_id)
                    continue
                context = self.context.assemble(block, index)
                for candidate in self._extract_candidates(context, diagnostics, run.run_id, block):
                    if candidate is None:
                        continue
                    counts["candidates"] += 1
                    atom, dedup = self._materialize_atom(
                        run, candidate, created, previous_atoms, diagnostics
                    )
                    if atom is None:
                        counts["duplicates"] += 1
                        continue
                    created.append(atom)
                    counts["created"] += 1
                    if atom.review_status is ReviewStatus.ACCEPTED:
                        counts["accepted"] += 1
                    elif atom.review_status is ReviewStatus.REJECTED:
                        counts["rejected"] += 1
                    else:
                        counts["review_required"] += 1
                    if dedup is not None and dedup.kind in (
                        DedupKind.NEAR,
                        DedupKind.CONFLICT,
                        DedupKind.NORMALIZED,
                    ) and dedup.existing is not None:
                        self._add_atom_relation_edge(
                            run,
                            dedup.existing.knowledge_id,
                            atom.knowledge_id,
                            EvidenceEdgeType.DUPLICATES
                            if dedup.kind in (DedupKind.NEAR, DedupKind.NORMALIZED)
                            else EvidenceEdgeType.CONTRADICTS,
                        )

        counts["reused"] = len(reused_ids)
        self._handle_orphaned_atoms(
            run,
            previous_run,
            block_dicts,
        )
        output_hash = _output_hash(created, reused_ids)
        final_counts = dict(counts)
        final_counts["created"] = len(created)
        completed = _utcnow()
        status = (
            RunStatus.PARTIAL
            if any(d.get("level") == "ERROR" for d in diagnostics)
            else RunStatus.COMPLETED
        )
        completed_run = self._persist(
            run, created, reused_ids, diagnostics, final_counts, output_hash, completed, status
        )
        self._ensure_atom_and_run_nodes(run, created)
        return AtomizationResult(run=completed_run, atoms=created, diagnostics=diagnostics)

    def _extract_candidates(
        self,
        context,
        diagnostics: list[dict[str, Any]],
        run_id: str,
        block: dict[str, Any],
    ) -> list[AtomCandidate]:
        candidates: list[AtomCandidate] = []
        for extractor in self.registry.all():
            try:
                candidates.extend(extractor.extract(context))
            except Exception as exc:  # noqa: BLE001 - one extractor must not break others
                diagnostics.append(
                    {
                        "level": "ERROR",
                        "code": "extractor-failed",
                        "message": str(exc),
                        "block_id": block.get("id"),
                        "extractor_id": extractor.extractor_id,
                    }
                )
        if self.model_extractor is not None:
            try:
                candidates.extend(self.model_extractor.extract(context))
            except Exception as exc:  # noqa: BLE001 - model failure must not break determinism
                diagnostics.append(
                    {
                        "level": "WARNING",
                        "code": "model-extractor-failed",
                        "message": str(exc),
                        "block_id": block.get("id"),
                        "extractor_id": self.model_extractor.extractor_id,
                    }
                )
        return candidates

    def _materialize_atom(
        self,
        run: AtomizationRun,
        candidate: AtomCandidate,
        created: list[KnowledgeAtom],
        previous_atoms: list[KnowledgeAtom],
        diagnostics: list[dict[str, Any]],
    ) -> tuple[KnowledgeAtom | None, Any]:
        comparison = created + previous_atoms
        dedup = dedup_candidate(candidate, comparison)
        if dedup.kind in (DedupKind.EXACT, DedupKind.NORMALIZED):
            return None, dedup
        status, reason, rule_id = initial_review_status(
            generation_method=candidate.generation_method.value,
            confidence=candidate.confidence,
            source_count=len(candidate.source_blocks),
            has_conflict=dedup.kind is DedupKind.CONFLICT,
            is_near_duplicate=dedup.kind is DedupKind.NEAR,
        )
        atom_id = knowledge_id(run.snapshot_id, candidate.content_hash)
        meta = dict(candidate.meta)
        meta.update(
            {
                "run_id": run.run_id,
                "source_id": run.source_id,
                "snapshot_id": run.snapshot_id,
            }
        )
        now = _utcnow()
        if status is ReviewStatus.ACCEPTED and self.auto_accept:
            meta["auto_rule_id"] = rule_id
        atom = KnowledgeAtom(
            **{
                **candidate.__dict__,
                "knowledge_id": atom_id,
                "review_status": status,
                "review_reason": reason,
                "supersedes": None,
                "source_compile_run": run.compile_run_id,
                "meta": meta,
                "created_at": now,
                "updated_at": now,
            }
        )
        return atom, dedup

    def _reuse_for_block(
        self,
        block: dict[str, Any],
        previous_atoms: list[KnowledgeAtom],
        previous_logical_to_block: dict[str, str],
    ) -> list[str]:
        """Reuse atoms whose PRIMARY source is this unchanged block."""
        reuse: list[str] = []
        previous_block_id = previous_logical_to_block.get(block.get("logical_block_id") or "")
        if previous_block_id is None:
            return reuse
        for atom in previous_atoms:
            if atom.review_status in (ReviewStatus.ACCEPTED, ReviewStatus.REVIEW_REQUIRED):
                for source in self.knowledge_repository.atom_sources(atom.knowledge_id):
                    if source["source_block_id"] == previous_block_id and source["role"] == "PRIMARY":
                        if atom.knowledge_id not in reuse:
                            reuse.append(atom.knowledge_id)
        return reuse

    def _handle_orphaned_atoms(
        self,
        run: AtomizationRun,
        previous_run: AtomizationRun | None,
        block_dicts: list[dict[str, Any]],
    ) -> None:
        """Atoms whose all sources disappeared must not stay ACCEPTED silently."""
        if previous_run is None:
            return
        current_logical_ids = {
            block.get("logical_block_id") for block in block_dicts if block.get("logical_block_id")
        }
        for atom in self.knowledge_repository.list_atoms(status="ACCEPTED"):
            sources = self.knowledge_repository.atom_sources(atom.knowledge_id)
            if not sources:
                continue
            source_logical: list[str] = []
            unresolved = False
            for source in sources:
                block = self.compiler_repository.get_block(source["source_block_id"])
                if block is None or not block.logical_block_id:
                    unresolved = True
                    break
                source_logical.append(block.logical_block_id)
            if unresolved or not source_logical:
                continue
            if all(logical_id not in current_logical_ids for logical_id in source_logical):
                self.knowledge_repository.update_atom_status(
                    atom.knowledge_id,
                    ReviewStatus.REVIEW_REQUIRED,
                    reason="all source blocks removed from snapshot",
                )
                self.knowledge_repository.enqueue_review(
                    atom.knowledge_id,
                    "all source blocks removed from snapshot",
                )

    # ------------------------------------------------------------ persistence
    def _persist(
        self,
        run: AtomizationRun,
        atoms: list[KnowledgeAtom],
        reused_ids: list[str],
        diagnostics: list[dict[str, Any]],
        counts: dict[str, int],
        output_hash: str,
        completed: datetime,
        status: RunStatus = RunStatus.COMPLETED,
    ) -> AtomizationRun:
        auto_decisions = [
            (atom, atom.meta["auto_rule_id"])
            for atom in atoms
            if atom.review_status is ReviewStatus.ACCEPTED and atom.meta.get("auto_rule_id")
        ]
        queues = [
            (atom, atom.review_reason or "requires review", atom.meta.get("auto_rule_id"))
            for atom in atoms
            if atom.review_status is not ReviewStatus.ACCEPTED
        ]
        completed_run = AtomizationRun(
            **{
                **run.__dict__,
                "status": status,
                "completed_at": completed,
                "output_hash": output_hash,
                "counts": counts,
                "diagnostics": diagnostics,
                "reused_atom_ids": reused_ids,
            }
        )
        self.knowledge_repository.persist_atomization(
            completed_run,
            atoms,
            auto_decisions,
            queues,
            diagnostics,
        )
        return completed_run

    def _register_extractors(self) -> None:
        for extractor in self.registry.all():
            self.knowledge_repository.upsert_extractor(
                extractor.extractor_id,
                extractor.extractor_version,
                extractor.atom_type.value,
            )
        if self.model_extractor is not None:
            self.knowledge_repository.upsert_extractor(
                self.model_extractor.extractor_id,
                self.model_extractor.extractor_version,
                "model-assisted",
            )

    # ------------------------------------------------------------ evidence
    def _ensure_source_nodes(
        self,
        compile_run,
        documents,
        block_dicts: list[dict[str, Any]],
    ) -> None:
        self.graph.upsert_node(
            EvidenceNode(
                node_id=f"node:CompileRun:{compile_run.run_id}",
                node_type=EvidenceNodeType.COMPILE_RUN,
                ref_id=compile_run.run_id,
                source_id=compile_run.source_id,
                snapshot_id=compile_run.snapshot_id,
                label=f"compile {compile_run.snapshot_id}",
            )
        )
        self.graph.upsert_node(
            EvidenceNode(
                node_id=f"node:SourceSnapshot:{compile_run.snapshot_id}",
                node_type=EvidenceNodeType.SOURCE_SNAPSHOT,
                ref_id=compile_run.snapshot_id,
                source_id=compile_run.source_id,
                snapshot_id=compile_run.snapshot_id,
                label="source snapshot",
            )
        )
        self.graph.add_edge(
            EvidenceEdge(
                edge_id=f"edge:{uuid.uuid4().hex}",
                edge_type=EvidenceEdgeType.COMPILED_FROM,
                from_node_id=f"node:CompileRun:{compile_run.run_id}",
                to_node_id=f"node:SourceSnapshot:{compile_run.snapshot_id}",
                creator_version=EXTRACTOR_VERSION,
                evidence={"compile_run": compile_run.run_id},
            )
        )
        for document in documents:
            file_node = f"node:SourceFile:{document.document_id}"
            self.graph.upsert_node(
                EvidenceNode(
                    node_id=file_node,
                    node_type=EvidenceNodeType.SOURCE_FILE,
                    ref_id=document.document_id,
                    source_id=compile_run.source_id,
                    snapshot_id=compile_run.snapshot_id,
                    label=document.file_path,
                )
            )
            self.graph.add_edge(
                EvidenceEdge(
                    edge_id=f"edge:{uuid.uuid4().hex}",
                    edge_type=EvidenceEdgeType.CONTAINS,
                    from_node_id=f"node:SourceSnapshot:{compile_run.snapshot_id}",
                    to_node_id=file_node,
                    creator_version=EXTRACTOR_VERSION,
                    evidence={"file": document.file_path},
                )
            )
        for block in block_dicts:
            block_node = f"node:SourceBlock:{block['id']}"
            self.graph.upsert_node(
                EvidenceNode(
                    node_id=block_node,
                    node_type=EvidenceNodeType.SOURCE_BLOCK,
                    ref_id=str(block["id"]),
                    source_id=compile_run.source_id,
                    snapshot_id=compile_run.snapshot_id,
                    label=str(block.get("file_path") or ""),
                )
            )
            self.graph.add_edge(
                EvidenceEdge(
                    edge_id=f"edge:{uuid.uuid4().hex}",
                    edge_type=EvidenceEdgeType.CONTAINS,
                    from_node_id=f"node:CompileRun:{compile_run.run_id}",
                    to_node_id=block_node,
                    creator_version=EXTRACTOR_VERSION,
                    evidence={"block": block["id"]},
                )
            )
            if block.get("block_type") == "EXPERIMENT_DECLARATION":
                self.graph.upsert_node(
                    EvidenceNode(
                        node_id=f"node:ExperimentDeclaration:{block['id']}",
                        node_type=EvidenceNodeType.EXPERIMENT_DECLARATION,
                        ref_id=str(block["id"]),
                        source_id=compile_run.source_id,
                        snapshot_id=compile_run.snapshot_id,
                        label=str(block.get("heading_path") or []),
                    )
                )
                self.graph.add_edge(
                    EvidenceEdge(
                        edge_id=f"edge:{uuid.uuid4().hex}",
                        edge_type=EvidenceEdgeType.CONTAINS,
                        from_node_id=f"node:ExperimentDeclaration:{block['id']}",
                        to_node_id=block_node,
                        creator_version=EXTRACTOR_VERSION,
                        evidence={},
                    )
                )

    def _ensure_atom_and_run_nodes(self, run: AtomizationRun, atoms: list[KnowledgeAtom]) -> None:
        self.graph.upsert_node(
            EvidenceNode(
                node_id=f"node:AtomizationRun:{run.run_id}",
                node_type=EvidenceNodeType.ATOMIZATION_RUN,
                ref_id=run.run_id,
                source_id=run.source_id,
                snapshot_id=run.snapshot_id,
                label=f"atomization {run.compile_run_id}",
            )
        )
        self.graph.add_edge(
            EvidenceEdge(
                edge_id=f"edge:{uuid.uuid4().hex}",
                edge_type=EvidenceEdgeType.COMPILED_FROM,
                from_node_id=f"node:AtomizationRun:{run.run_id}",
                to_node_id=f"node:CompileRun:{run.compile_run_id}",
                creator_version=EXTRACTOR_VERSION,
                evidence={},
            )
        )
        for atom in atoms:
            atom_node = f"node:KnowledgeAtom:{atom.knowledge_id}"
            self.graph.upsert_node(
                EvidenceNode(
                    node_id=atom_node,
                    node_type=EvidenceNodeType.KNOWLEDGE_ATOM,
                    ref_id=atom.knowledge_id,
                    source_id=run.source_id,
                    snapshot_id=run.snapshot_id,
                    label=atom.title,
                )
            )
            self.graph.add_edge(
                EvidenceEdge(
                    edge_id=f"edge:{uuid.uuid4().hex}",
                    edge_type=EvidenceEdgeType.CONTAINS,
                    from_node_id=f"node:AtomizationRun:{run.run_id}",
                    to_node_id=atom_node,
                    creator_version=EXTRACTOR_VERSION,
                    evidence={},
                )
            )
            self.graph.add_edge(
                EvidenceEdge(
                    edge_id=f"edge:{uuid.uuid4().hex}",
                    edge_type=EvidenceEdgeType.DERIVED_FROM,
                    from_node_id=atom_node,
                    to_node_id=f"node:CompileRun:{run.compile_run_id}",
                    creator_version=EXTRACTOR_VERSION,
                    evidence={"compile_run": run.compile_run_id},
                )
            )
            for source in self.knowledge_repository.atom_sources(atom.knowledge_id):
                block_node = f"node:SourceBlock:{source['source_block_id']}"
                if self.knowledge_repository.node_exists(block_node):
                    self.graph.add_edge(
                        EvidenceEdge(
                            edge_id=f"edge:{uuid.uuid4().hex}",
                            edge_type=EvidenceEdgeType.DERIVED_FROM,
                            from_node_id=atom_node,
                            to_node_id=block_node,
                            creator_version=EXTRACTOR_VERSION,
                            evidence={"role": source["role"]},
                        )
                    )

    def _add_atom_relation_edge(
        self,
        run: AtomizationRun,
        from_atom_id: str,
        to_atom_id: str,
        edge_type: EvidenceEdgeType,
    ) -> None:
        from_node = f"node:KnowledgeAtom:{from_atom_id}"
        to_node = f"node:KnowledgeAtom:{to_atom_id}"
        if not self.knowledge_repository.node_exists(from_node):
            self.graph.upsert_node(
                EvidenceNode(
                    node_id=from_node,
                    node_type=EvidenceNodeType.KNOWLEDGE_ATOM,
                    ref_id=from_atom_id,
                    source_id=run.source_id,
                    snapshot_id=run.snapshot_id,
                )
            )
        if not self.knowledge_repository.node_exists(to_node):
            self.graph.upsert_node(
                EvidenceNode(
                    node_id=to_node,
                    node_type=EvidenceNodeType.KNOWLEDGE_ATOM,
                    ref_id=to_atom_id,
                    source_id=run.source_id,
                    snapshot_id=run.snapshot_id,
                )
            )
        self.graph.add_edge(
            EvidenceEdge(
                edge_id=f"edge:{uuid.uuid4().hex}",
                edge_type=edge_type,
                from_node_id=from_node,
                to_node_id=to_node,
                creator_version=EXTRACTOR_VERSION,
                evidence={},
            )
        )

    # ------------------------------------------------------------ queries
    def _result_from_run(self, run: AtomizationRun) -> AtomizationResult:
        atoms = self.knowledge_repository.list_atoms()
        run_atoms = [atom for atom in atoms if atom.meta.get("run_id") == run.run_id]
        return AtomizationResult(
            run=run,
            atoms=run_atoms,
            diagnostics=self.knowledge_repository.diagnostics(run.run_id),
        )

    def status(self, compile_run_id: str) -> RunStatus | None:
        run = self.knowledge_repository.latest_run_for_compile_run(compile_run_id)
        return run.status if run else None

    def inspect(self, knowledge_id: str) -> KnowledgeAtom | None:
        return self.knowledge_repository.get_atom(knowledge_id)

    def list(self, status: str | None = None) -> list[KnowledgeAtom]:
        return self.knowledge_repository.list_atoms(status=status)

    def review_queue(self, *, status: str = "PENDING") -> list[dict[str, Any]]:
        return self.knowledge_repository.review_queue(status=status)

    def accept(self, knowledge_id: str, reason: str, *, reviewer_id: str = "cli") -> KnowledgeAtom:
        atom = self.knowledge_repository.get_atom(knowledge_id)
        if atom is None:
            raise AtomizerError(ErrorCode.COMPILE_NOT_FOUND, f"unknown atom {knowledge_id}")
        sources = self.knowledge_repository.atom_sources(knowledge_id)
        if not sources:
            raise AtomizerError(
                ErrorCode.COMPILE_INVALID,
                f"atom {knowledge_id} has no sources and cannot be accepted",
            )
        self.knowledge_repository.update_atom_status(knowledge_id, ReviewStatus.ACCEPTED, reason=reason)
        self.knowledge_repository.record_decision(
            ReviewDecision(
                decision_id=f"dec:{uuid.uuid4().hex}",
                atom_id=knowledge_id,
                decision="ACCEPT",
                reviewer_type=ReviewerType.HUMAN.value,
                reviewer_id=reviewer_id,
                reason=reason,
                decided_at=_utcnow(),
            )
        )
        return self.knowledge_repository.get_atom(knowledge_id)  # type: ignore[return-value]

    def reject(self, knowledge_id: str, reason: str, *, reviewer_id: str = "cli") -> KnowledgeAtom:
        atom = self.knowledge_repository.get_atom(knowledge_id)
        if atom is None:
            raise AtomizerError(ErrorCode.COMPILE_NOT_FOUND, f"unknown atom {knowledge_id}")
        self.knowledge_repository.update_atom_status(knowledge_id, ReviewStatus.REJECTED, reason=reason)
        self.knowledge_repository.record_decision(
            ReviewDecision(
                decision_id=f"dec:{uuid.uuid4().hex}",
                atom_id=knowledge_id,
                decision="REJECT",
                reviewer_type=ReviewerType.HUMAN.value,
                reviewer_id=reviewer_id,
                reason=reason,
                decided_at=_utcnow(),
            )
        )
        return self.knowledge_repository.get_atom(knowledge_id)  # type: ignore[return-value]


def _block_dict(block, compile_run_id: str) -> dict[str, Any]:
    return {
        "id": block.snapshot_block_id,
        "compile_run_id": compile_run_id,
        "snapshot_id": block.snapshot_id,
        "document_id": block.document_id,
        "file_path": block.file_path,
        "block_type": block.block_type.value,
        "ordinal": block.ordinal,
        "heading_path": block.heading_path,
        "logical_block_id": block.logical_block_id,
        "content_hash": block.content_hash,
        "raw_content": block.raw_content,
        "normalized_content": block.normalized_content,
        "start_line": block.start_line,
        "end_line": block.end_line,
        "meta": block.meta,
    }


def _document_dict(document) -> dict[str, Any]:
    return {
        "document_id": document.document_id,
        "compile_run_id": document.compile_run_id,
        "snapshot_id": document.snapshot_id,
        "file_path": document.file_path,
        "file_class": document.file_class.value,
        "file_type": document.file_type,
        "status": document.status.value,
        "document_order": document.document_order,
    }


def _sha256(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def _output_hash(atoms: list[KnowledgeAtom], reused_ids: list[str]) -> str:
    digest = hashlib.sha256()
    for atom in sorted(atoms, key=lambda a: a.knowledge_id):
        digest.update(
            f"{atom.knowledge_id}\n{atom.review_status.value}\n{atom.content_hash}\n".encode("utf-8")
        )
    for atom_id in sorted(reused_ids):
        digest.update(f"reused:{atom_id}\n".encode("utf-8"))
    return digest.hexdigest()


def _utcnow() -> datetime:
    return datetime.now().astimezone().replace(tzinfo=None)
