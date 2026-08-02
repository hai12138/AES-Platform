"""Persistence for the S4 knowledge domain."""

from __future__ import annotations

import json
import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import select, update

from aes_knowledge.model import (
    AtomizationRun,
    EvidenceEdge,
    EvidenceNode,
    EvidenceNodeType,
    GenerationMethod,
    KnowledgeAtom,
    KnowledgeType,
    ReviewDecision,
    ReviewStatus,
    RunStatus,
)
from aes_knowledge.storage.models import (
    AtomReviewDecisionModel,
    AtomReviewQueueModel,
    AtomizationRunModel,
    EvidenceEdgeModel,
    EvidenceNodeModel,
    ExtractionDiagnosticModel,
    ExtractorRegistryModel,
    KnowledgeAtomModel,
    KnowledgeAtomSourceModel,
    KnowledgeAtomVersionModel,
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


class KnowledgeRepository:
    def __init__(self, handle: StorageHandle) -> None:
        self.handle = handle

    # ---- runs ----
    def create_run(self, run: AtomizationRun) -> None:
        with self.handle.session() as session:
            session.add(
                AtomizationRunModel(
                    id=run.run_id,
                    compile_run_id=run.compile_run_id,
                    source_id=run.source_id,
                    snapshot_id=run.snapshot_id,
                    status=run.status.value,
                    context_version=run.context_version,
                    extractor_version=run.extractor_version,
                    prompt_version=run.prompt_version,
                    input_hash=run.input_hash,
                    output_hash=run.output_hash,
                    started_at=run.started_at,
                    completed_at=run.completed_at,
                    counts=_dumps(run.counts),
                    diagnostics=_dumps(run.diagnostics),
                    incremental=run.incremental,
                    based_on_run_id=run.based_on_run_id,
                    reused_atom_ids=_dumps(run.reused_atom_ids),
                    created_at=_now(),
                )
            )

    def get_run(self, run_id: str) -> AtomizationRun | None:
        with self.handle.session() as session:
            row = session.get(AtomizationRunModel, run_id)
            if row is None:
                return None
            return AtomizationRun(
                run_id=row.id,
                compile_run_id=row.compile_run_id,
                source_id=row.source_id,
                snapshot_id=row.snapshot_id,
                status=RunStatus(row.status),
                context_version=row.context_version,
                extractor_version=row.extractor_version,
                prompt_version=row.prompt_version,
                input_hash=row.input_hash,
                output_hash=row.output_hash,
                started_at=row.started_at,
                completed_at=row.completed_at,
                counts=_loads(row.counts, {}),
                diagnostics=_loads(row.diagnostics, []),
                incremental=row.incremental,
                based_on_run_id=row.based_on_run_id,
                reused_atom_ids=_loads(row.reused_atom_ids, []),
            )

    def get_run_by_compile_input(
        self,
        compile_run_id: str,
        context_version: str,
        extractor_version: str,
        prompt_version: str,
    ) -> AtomizationRun | None:
        with self.handle.session() as session:
            row = session.scalar(
                select(AtomizationRunModel).where(
                    AtomizationRunModel.compile_run_id == compile_run_id,
                    AtomizationRunModel.context_version == context_version,
                    AtomizationRunModel.extractor_version == extractor_version,
                    AtomizationRunModel.prompt_version == prompt_version,
                )
            )
            return self.get_run(row.id) if row else None

    def latest_run_for_compile_run(self, compile_run_id: str) -> AtomizationRun | None:
        with self.handle.session() as session:
            row = session.scalar(
                select(AtomizationRunModel)
                .where(AtomizationRunModel.compile_run_id == compile_run_id)
                .order_by(AtomizationRunModel.started_at.desc())
            )
            return self.get_run(row.id) if row else None

    def list_runs(self, compile_run_id: str) -> list[AtomizationRun]:
        with self.handle.session() as session:
            rows = session.scalars(
                select(AtomizationRunModel)
                .where(AtomizationRunModel.compile_run_id == compile_run_id)
                .order_by(AtomizationRunModel.started_at)
            ).all()
            return [self.get_run(row.id) for row in rows if row is not None]  # type: ignore[list-item]

    def update_run(
        self,
        run_id: str,
        *,
        status: RunStatus,
        completed_at: datetime,
        output_hash: str | None,
        counts: dict[str, int],
        diagnostics: list[dict[str, Any]],
        reused_atom_ids: list[str] | None = None,
    ) -> None:
        values: dict[str, Any] = {
            "status": status.value,
            "completed_at": completed_at,
            "output_hash": output_hash,
            "counts": _dumps(counts),
            "diagnostics": _dumps(diagnostics),
        }
        if reused_atom_ids is not None:
            values["reused_atom_ids"] = _dumps(reused_atom_ids)
        with self.handle.session() as session:
            session.execute(
                update(AtomizationRunModel).where(AtomizationRunModel.id == run_id).values(**values)
            )

    def delete_run(self, run_id: str) -> None:
        with self.handle.session() as session:
            row = session.get(AtomizationRunModel, run_id)
            if row is not None:
                session.delete(row)

    # ---- atoms ----
    def get_atom(self, atom_id: str) -> KnowledgeAtom | None:
        with self.handle.session() as session:
            row = session.get(KnowledgeAtomModel, atom_id)
            return _atom_from_model(row) if row else None

    def list_atoms(self, *, status: str | None = None, atom_type: str | None = None) -> list[KnowledgeAtom]:
        with self.handle.session() as session:
            query = select(KnowledgeAtomModel).order_by(KnowledgeAtomModel.created_at)
            if status:
                query = query.where(KnowledgeAtomModel.review_status == status)
            if atom_type:
                query = query.where(KnowledgeAtomModel.atom_type == atom_type)
            rows = session.scalars(query).all()
            return [_atom_from_model(row) for row in rows]

    def atoms_by_hash(self, content_hash: str) -> list[KnowledgeAtom]:
        with self.handle.session() as session:
            rows = session.scalars(
                select(KnowledgeAtomModel).where(KnowledgeAtomModel.content_hash == content_hash)
            ).all()
            return [_atom_from_model(row) for row in rows]

    def atoms_for_block(self, block_id: str) -> list[KnowledgeAtom]:
        with self.handle.session() as session:
            rows = session.scalars(
                select(KnowledgeAtomModel)
                .join(KnowledgeAtomSourceModel, KnowledgeAtomSourceModel.atom_id == KnowledgeAtomModel.id)
                .where(KnowledgeAtomSourceModel.source_block_id == block_id)
            ).all()
            return [_atom_from_model(row) for row in rows]

    def create_atom(self, atom: KnowledgeAtom) -> None:
        with self.handle.session() as session:
            session.add(_atom_to_model(atom))
            session.flush()
            for source in atom.source_blocks:
                session.add(
                    KnowledgeAtomSourceModel(
                        id=f"src:{uuid.uuid4().hex}",
                        atom_id=atom.knowledge_id,
                        source_block_id=source.source_block_id,
                        source_compile_run=source.source_compile_run,
                        role=source.role.value,
                        span=_dumps(source.span),
                    )
                )
            session.add(
                KnowledgeAtomVersionModel(
                    id=f"ver:{uuid.uuid4().hex}",
                    atom_id=atom.knowledge_id,
                    version=1,
                    content_hash=atom.content_hash,
                    statement=atom.statement,
                    snapshot_id=str(atom.meta.get("snapshot_id", "")),
                    change_kind="CREATED",
                    created_at=_now(),
                )
            )

    def persist_atomization(
        self,
        run: AtomizationRun,
        atoms: list[KnowledgeAtom],
        auto_decisions: list[tuple[KnowledgeAtom, str]],
        queues: list[tuple[KnowledgeAtom, str, str | None]],
        diagnostics: list[dict[str, Any]],
    ) -> None:
        """Persist a whole atomization run in ONE transaction.

        Any failure rolls back everything: no ACCEPTED half-products, no
        orphan rows, and the run row reflects the attempted status.
        """
        now = _now()
        with self.handle.session() as session:
            run_row = session.get(AtomizationRunModel, run.run_id)
            if run_row is None:
                session.add(
                    AtomizationRunModel(
                        id=run.run_id,
                        compile_run_id=run.compile_run_id,
                        source_id=run.source_id,
                        snapshot_id=run.snapshot_id,
                        status=run.status.value,
                        context_version=run.context_version,
                        extractor_version=run.extractor_version,
                        prompt_version=run.prompt_version,
                        input_hash=run.input_hash,
                        output_hash=run.output_hash,
                        started_at=run.started_at,
                        completed_at=run.completed_at,
                        counts=_dumps(run.counts),
                        diagnostics=_dumps(run.diagnostics),
                        incremental=run.incremental,
                        based_on_run_id=run.based_on_run_id,
                        reused_atom_ids=_dumps(run.reused_atom_ids),
                        created_at=now,
                    )
                )
            else:
                run_row.status = run.status.value
                run_row.completed_at = run.completed_at
                run_row.output_hash = run.output_hash
                run_row.counts = _dumps(run.counts)
                run_row.diagnostics = _dumps(run.diagnostics)
                run_row.reused_atom_ids = _dumps(run.reused_atom_ids)
            session.flush()

            for atom in atoms:
                session.add(_atom_to_model(atom))
            session.flush()
            for atom in atoms:
                for source in atom.source_blocks:
                    session.add(
                        KnowledgeAtomSourceModel(
                            id=f"src:{uuid.uuid4().hex}",
                            atom_id=atom.knowledge_id,
                            source_block_id=source.source_block_id,
                            source_compile_run=source.source_compile_run,
                            role=source.role.value,
                            span=_dumps(source.span),
                        )
                    )
                session.add(
                    KnowledgeAtomVersionModel(
                        id=f"ver:{uuid.uuid4().hex}",
                        atom_id=atom.knowledge_id,
                        version=1,
                        content_hash=atom.content_hash,
                        statement=atom.statement,
                        snapshot_id=str(atom.meta.get("snapshot_id", "")),
                        change_kind="CREATED",
                        created_at=now,
                    )
                )
            session.flush()

            for atom, rule_id in auto_decisions:
                session.add(
                    AtomReviewDecisionModel(
                        id=f"dec:{uuid.uuid4().hex}",
                        atom_id=atom.knowledge_id,
                        decision="ACCEPT",
                        reviewer_type="AUTO_RULE",
                        reviewer_id="atomizer",
                        reason="deterministic validation passed",
                        rule_id=rule_id,
                        decided_at=now,
                    )
                )
            for atom, reason, rule_id in queues:
                session.add(
                    AtomReviewQueueModel(
                        id=f"queue:{uuid.uuid4().hex}",
                        atom_id=atom.knowledge_id,
                        reason=reason,
                        rule_id=rule_id,
                        status="PENDING",
                        created_at=now,
                    )
                )
            for diagnostic in diagnostics:
                session.add(
                    ExtractionDiagnosticModel(
                        id=f"diag:{uuid.uuid4().hex}",
                        run_id=run.run_id,
                        atom_id=diagnostic.get("atom_id"),
                        block_id=diagnostic.get("block_id"),
                        level=diagnostic["level"],
                        code=diagnostic["code"],
                        message=diagnostic["message"],
                        extractor_id=diagnostic.get("extractor_id"),
                        meta=_dumps(diagnostic.get("meta") or {}),
                    )
                )

    def update_atom_status(
        self,
        atom_id: str,
        status: ReviewStatus,
        *,
        reason: str | None = None,
        supersedes: str | None = None,
    ) -> None:
        with self.handle.session() as session:
            row = session.get(KnowledgeAtomModel, atom_id)
            if row is None:
                return
            row.review_status = status.value
            if reason is not None:
                row.review_reason = reason
            if supersedes is not None:
                row.supersedes = supersedes
            row.updated_at = _now()

    def atom_sources(self, atom_id: str) -> list[dict[str, Any]]:
        with self.handle.session() as session:
            rows = session.scalars(
                select(KnowledgeAtomSourceModel).where(
                    KnowledgeAtomSourceModel.atom_id == atom_id
                )
            ).all()
            return [
                {
                    "source_block_id": row.source_block_id,
                    "source_compile_run": row.source_compile_run,
                    "role": row.role,
                    "span": _loads(row.span, {}),
                }
                for row in rows
            ]

    # ---- review queue / decisions ----
    def enqueue_review(self, atom_id: str, reason: str, rule_id: str | None = None) -> None:
        with self.handle.session() as session:
            existing = session.scalar(
                select(AtomReviewQueueModel).where(
                    AtomReviewQueueModel.atom_id == atom_id,
                    AtomReviewQueueModel.status == "PENDING",
                )
            )
            if existing is None:
                session.add(
                    AtomReviewQueueModel(
                        id=f"queue:{uuid.uuid4().hex}",
                        atom_id=atom_id,
                        reason=reason,
                        rule_id=rule_id,
                        status="PENDING",
                        created_at=_now(),
                    )
                )

    def review_queue(self, *, status: str = "PENDING") -> list[dict[str, Any]]:
        with self.handle.session() as session:
            rows = session.scalars(
                select(AtomReviewQueueModel)
                .where(AtomReviewQueueModel.status == status)
                .order_by(AtomReviewQueueModel.created_at)
            ).all()
            return [
                {
                    "id": row.id,
                    "atom_id": row.atom_id,
                    "reason": row.reason,
                    "rule_id": row.rule_id,
                    "status": row.status,
                    "created_at": row.created_at,
                }
                for row in rows
            ]

    def record_decision(self, decision: ReviewDecision) -> None:
        with self.handle.session() as session:
            session.add(
                AtomReviewDecisionModel(
                    id=decision.decision_id,
                    atom_id=decision.atom_id,
                    decision=decision.decision,
                    reviewer_type=decision.reviewer_type,
                    reviewer_id=decision.reviewer_id,
                    reason=decision.reason,
                    rule_id=decision.rule_id,
                    decided_at=decision.decided_at or _now(),
                )
            )
            session.execute(
                update(AtomReviewQueueModel)
                .where(AtomReviewQueueModel.atom_id == decision.atom_id)
                .values(status="DECIDED", decided_at=_now())
            )

    def decisions_for_atom(self, atom_id: str) -> list[dict[str, Any]]:
        with self.handle.session() as session:
            rows = session.scalars(
                select(AtomReviewDecisionModel)
                .where(AtomReviewDecisionModel.atom_id == atom_id)
                .order_by(AtomReviewDecisionModel.decided_at)
            ).all()
            return [
                {
                    "decision_id": row.id,
                    "decision": row.decision,
                    "reviewer_type": row.reviewer_type,
                    "reviewer_id": row.reviewer_id,
                    "reason": row.reason,
                    "rule_id": row.rule_id,
                    "decided_at": row.decided_at,
                }
                for row in rows
            ]

    # ---- evidence graph ----
    def upsert_node(self, node: EvidenceNode) -> None:
        with self.handle.session() as session:
            row = session.get(EvidenceNodeModel, node.node_id)
            if row is None:
                session.add(
                    EvidenceNodeModel(
                        node_id=node.node_id,
                        node_type=node.node_type.value,
                        ref_id=node.ref_id,
                        source_id=node.source_id,
                        snapshot_id=node.snapshot_id,
                        label=node.label,
                        meta=_dumps(node.meta),
                        created_at=_now(),
                    )
                )
            else:
                row.label = node.label
                row.meta = _dumps(node.meta)

    def get_node(self, node_id: str) -> EvidenceNode | None:
        with self.handle.session() as session:
            row = session.get(EvidenceNodeModel, node_id)
            if row is None:
                return None
            return EvidenceNode(
                node_id=row.node_id,
                node_type=EvidenceNodeType(row.node_type),
                ref_id=row.ref_id,
                source_id=row.source_id,
                snapshot_id=row.snapshot_id,
                label=row.label,
                meta=_loads(row.meta, {}),
            )

    def node_exists(self, node_id: str) -> bool:
        with self.handle.session() as session:
            return session.get(EvidenceNodeModel, node_id) is not None

    def create_edge(self, edge: EvidenceEdge) -> None:
        with self.handle.session() as session:
            existing = session.scalar(
                select(EvidenceEdgeModel).where(
                    EvidenceEdgeModel.from_node_id == edge.from_node_id,
                    EvidenceEdgeModel.to_node_id == edge.to_node_id,
                    EvidenceEdgeModel.edge_type == edge.edge_type.value,
                )
            )
            if existing is None:
                session.add(
                    EvidenceEdgeModel(
                        id=edge.edge_id,
                        edge_type=edge.edge_type.value,
                        from_node_id=edge.from_node_id,
                        to_node_id=edge.to_node_id,
                        confidence=edge.confidence,
                        creation_method=edge.creation_method,
                        creator_version=edge.creator_version,
                        evidence=_dumps(edge.evidence),
                        review_status=edge.review_status.value,
                        created_at=_now(),
                    )
                )

    def edges(self) -> list[dict[str, Any]]:
        with self.handle.session() as session:
            rows = session.scalars(select(EvidenceEdgeModel)).all()
            return [
                {
                    "edge_id": row.id,
                    "edge_type": row.edge_type,
                    "from_node_id": row.from_node_id,
                    "to_node_id": row.to_node_id,
                    "confidence": row.confidence,
                    "creation_method": row.creation_method,
                    "creator_version": row.creator_version,
                    "evidence": _loads(row.evidence, {}),
                    "review_status": row.review_status,
                }
                for row in rows
            ]

    def neighbors(self, node_id: str) -> list[dict[str, Any]]:
        with self.handle.session() as session:
            rows = session.scalars(
                select(EvidenceEdgeModel).where(
                    (EvidenceEdgeModel.from_node_id == node_id)
                    | (EvidenceEdgeModel.to_node_id == node_id)
                )
            ).all()
            return [
                {
                    "edge_id": row.id,
                    "edge_type": row.edge_type,
                    "from_node_id": row.from_node_id,
                    "to_node_id": row.to_node_id,
                }
                for row in rows
            ]

    # ---- diagnostics / registry ----
    def add_diagnostic(self, run_id: str, diagnostic: dict[str, Any]) -> None:
        with self.handle.session() as session:
            session.add(
                ExtractionDiagnosticModel(
                    id=f"diag:{uuid.uuid4().hex}",
                    run_id=run_id,
                    atom_id=diagnostic.get("atom_id"),
                    block_id=diagnostic.get("block_id"),
                    level=diagnostic["level"],
                    code=diagnostic["code"],
                    message=diagnostic["message"],
                    extractor_id=diagnostic.get("extractor_id"),
                    meta=_dumps(diagnostic.get("meta") or {}),
                )
            )

    def diagnostics(self, run_id: str) -> list[dict[str, Any]]:
        with self.handle.session() as session:
            rows = session.scalars(
                select(ExtractionDiagnosticModel)
                .where(ExtractionDiagnosticModel.run_id == run_id)
                .order_by(ExtractionDiagnosticModel.id)
            ).all()
            return [
                {
                    "level": row.level,
                    "code": row.code,
                    "message": row.message,
                    "atom_id": row.atom_id,
                    "block_id": row.block_id,
                    "extractor_id": row.extractor_id,
                    "meta": _loads(row.meta, {}),
                }
                for row in rows
            ]

    def upsert_extractor(self, extractor_id: str, version: str, description: str) -> None:
        with self.handle.session() as session:
            row = session.get(ExtractorRegistryModel, extractor_id)
            if row is None:
                session.add(
                    ExtractorRegistryModel(
                        extractor_id=extractor_id,
                        extractor_version=version,
                        description=description,
                        enabled=True,
                        config="{}",
                        updated_at=_now(),
                    )
                )
            else:
                row.extractor_version = version
                row.updated_at = _now()


def _atom_to_model(atom: KnowledgeAtom) -> KnowledgeAtomModel:
    return KnowledgeAtomModel(
        id=atom.knowledge_id,
        run_id=atom.meta.get("run_id", ""),
        source_id=atom.meta.get("source_id", ""),
        snapshot_id=atom.meta.get("snapshot_id", ""),
        atom_type=atom.atom_type.value,
        title=atom.title,
        statement=atom.statement,
        description=atom.description,
        applies_to=_dumps(atom.applies_to),
        preconditions=_dumps(atom.preconditions),
        recommended_actions=_dumps(atom.recommended_actions),
        prohibited_actions=_dumps(atom.prohibited_actions),
        limitations=_dumps(atom.limitations),
        exceptions=_dumps(atom.exceptions),
        generation_method=atom.generation_method.value,
        extractor_id=atom.extractor_id,
        extractor_version=atom.extractor_version,
        model_provider=atom.model_provider,
        model_name=atom.model_name,
        model_version=atom.model_version,
        prompt_id=atom.prompt_id,
        prompt_version=atom.prompt_version,
        confidence=atom.confidence,
        review_status=atom.review_status.value,
        review_reason=atom.review_reason,
        supersedes=atom.supersedes,
        source_compile_run=atom.source_compile_run,
        content_hash=atom.content_hash,
        meta=_dumps({key: value for key, value in atom.meta.items() if key not in ("run_id", "source_id", "snapshot_id")}),
        created_at=atom.created_at or _now(),
        updated_at=atom.updated_at or _now(),
    )


def _atom_from_model(row: KnowledgeAtomModel) -> KnowledgeAtom:
    meta = _loads(row.meta, {})
    meta.update(
        {
            "run_id": row.run_id,
            "source_id": row.source_id,
            "snapshot_id": row.snapshot_id,
        }
    )
    return KnowledgeAtom(
        knowledge_id=row.id,
        atom_type=KnowledgeType(row.atom_type),
        title=row.title,
        statement=row.statement,
        description=row.description,
        applies_to=_loads(row.applies_to, []),
        preconditions=_loads(row.preconditions, []),
        recommended_actions=_loads(row.recommended_actions, []),
        prohibited_actions=_loads(row.prohibited_actions, []),
        limitations=_loads(row.limitations, []),
        exceptions=_loads(row.exceptions, []),
        generation_method=GenerationMethod(row.generation_method),
        extractor_id=row.extractor_id,
        extractor_version=row.extractor_version,
        model_provider=row.model_provider,
        model_name=row.model_name,
        model_version=row.model_version,
        prompt_id=row.prompt_id,
        prompt_version=row.prompt_version,
        confidence=row.confidence,
        review_status=ReviewStatus(row.review_status),
        review_reason=row.review_reason,
        supersedes=row.supersedes,
        source_compile_run=row.source_compile_run,
        meta=meta,
        created_at=row.created_at,
        updated_at=row.updated_at,
    )
