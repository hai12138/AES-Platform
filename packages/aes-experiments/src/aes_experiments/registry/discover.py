"""Deterministic experiment discovery from a CompileRun (S5)."""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from sqlalchemy import select

from aes_book.compiler.model import AnnotationType, BlockType
from aes_book.storage.compiler_models import SourceBlockAnnotationModel
from aes_book.storage.compiler_repository import CompilerRepository
from aes_book.storage.repository import SourceRepository
from aes_core.errors import ErrorCode, SourceError
from aes_experiments.model import (
    ExperimentCandidate,
    RegistryStatus,
    RiskLevel,
)
from aes_experiments.registry.upstream import import_upstream_status
from aes_experiments.storage.repository import ExperimentRepository
from aes_storage.engine import StorageHandle

EXPERIMENT_NUMBER_RE = re.compile(r"(\d+(?:-\d+)+)")
TITLE_RE = re.compile(r"^(?:实验\s*)?(.+)$")
SLUG_RE = re.compile(r"[^a-z0-9]+")


def _sha256(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def _slug(value: str) -> str:
    return SLUG_RE.sub("-", value.lower()).strip("-")[:32]


def experiment_id_for(source_id: str, experiment_number: str | None, title: str) -> str:
    """Stable public experiment id: EXP-<source>-<number|slug>."""
    source_slug = _slug(source_id) or "exp"
    if experiment_number:
        return f"EXP-{source_slug}-{experiment_number}"
    return f"EXP-{source_slug}-{_slug(title) or 'unknown'}"


def candidate_id_for(dedup_key: str) -> str:
    return f"CAN-{_sha256(dedup_key)[:16]}"


@dataclass(frozen=True)
class DiscoveryResult:
    compile_run_id: str
    created: int
    reused: int
    candidates: list[ExperimentCandidate]
    diagnostics: list[dict[str, Any]] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "compile_run_id": self.compile_run_id,
            "created": self.created,
            "reused": self.reused,
            "candidate_count": len(self.candidates),
            "candidates": [candidate.to_dict() for candidate in self.candidates],
            "diagnostics": self.diagnostics,
        }


class DiscoverError(SourceError):
    pass


class ExperimentDiscoverer:
    def __init__(
        self,
        compiler_repository: CompilerRepository,
        source_repository: SourceRepository,
        experiment_repository: ExperimentRepository,
        handle: StorageHandle,
    ) -> None:
        self.compiler_repository = compiler_repository
        self.source_repository = source_repository
        self.experiment_repository = experiment_repository
        self.handle = handle

    def discover(
        self,
        compile_run_id: str,
        *,
        incremental: bool = True,
    ) -> DiscoveryResult:
        compile_run = self.compiler_repository.get_run(compile_run_id)
        if compile_run is None:
            raise DiscoverError(ErrorCode.COMPILE_NOT_FOUND, f"unknown compile run {compile_run_id}")
        if not compile_run.usable:
            raise DiscoverError(
                ErrorCode.COMPILE_INVALID,
                f"compile run {compile_run_id} is not usable (status {compile_run.status.value})",
            )
        snapshot = self.source_repository.get_snapshot(compile_run.snapshot_id)
        if snapshot is None:
            raise DiscoverError(
                ErrorCode.SNAPSHOT_NOT_FOUND, f"unknown snapshot {compile_run.snapshot_id}"
            )

        blocks = self.compiler_repository.get_blocks_for_run(compile_run_id)
        annotations = self._annotations_for_run(compile_run_id)
        status_entries = snapshot.meta.get("status_file_entries") or []
        status_by_id = {entry.get("experiment_id"): entry for entry in status_entries if entry}
        external_refs = self.source_repository.external_references(snapshot.snapshot_id)

        candidates = self._build_candidates(
            compile_run_id=compile_run_id,
            source_id=compile_run.source_id,
            snapshot_id=compile_run.snapshot_id,
            blocks=blocks,
            annotations=annotations,
            status_by_id=status_by_id,
            external_refs=external_refs,
            status_file_path=snapshot.status_file_path,
        )

        created = 0
        reused = 0
        persisted: list[ExperimentCandidate] = []
        for candidate in candidates:
            if incremental and self.experiment_repository.get_candidate(candidate.candidate_id):
                reused += 1
                existing = self.experiment_repository.get_candidate(candidate.candidate_id)
                if existing is not None:
                    persisted.append(existing)
                continue
            self.experiment_repository.create_candidate(candidate)
            created += 1
            persisted.append(candidate)
        diagnostics = [
            {
                "level": "WARNING",
                "code": "missing-fields",
                "message": f"candidate {candidate.experiment_id} missing: "
                f"{', '.join(candidate.missing_fields)}",
            }
            for candidate in persisted
            if candidate.missing_fields
        ]
        return DiscoveryResult(
            compile_run_id=compile_run_id,
            created=created,
            reused=reused,
            candidates=persisted,
            diagnostics=diagnostics,
        )

    def _annotations_for_run(self, compile_run_id: str) -> list[dict[str, Any]]:
        with self.handle.session() as session:
            rows = session.scalars(
                select(SourceBlockAnnotationModel).where(
                    SourceBlockAnnotationModel.compile_run_id == compile_run_id
                )
            ).all()
            return [
                {
                    "block_id": row.block_id,
                    "annotation_type": row.annotation_type,
                    "value": row.value,
                    "line_no": row.line_no,
                    "meta": self._loads(row.meta),
                }
                for row in rows
            ]

    @staticmethod
    def _loads(value: str) -> dict[str, Any]:
        import json

        try:
            return json.loads(value)
        except json.JSONDecodeError:
            return {}

    def _build_candidates(
        self,
        *,
        compile_run_id: str,
        source_id: str,
        snapshot_id: str,
        blocks: list[Any],
        annotations: list[dict[str, Any]],
        status_by_id: dict[str, dict[str, Any]],
        external_refs: list[Any],
        status_file_path: str | None,
    ) -> list[ExperimentCandidate]:
        # index annotations by block id
        ann_by_block: dict[str, list[dict[str, Any]]] = {}
        for annotation in annotations:
            ann_by_block.setdefault(annotation["block_id"], []).append(annotation)

        declaration_blocks: list[tuple[Any, list[dict[str, Any]]]] = []
        for block in blocks:
            block_annotations = ann_by_block.get(block.snapshot_block_id, [])
            is_declaration = block.block_type is BlockType.EXPERIMENT_DECLARATION or any(
                a["annotation_type"] in (
                    AnnotationType.EXPERIMENT_TITLE.value,
                    AnnotationType.EXPERIMENT_ID.value,
                    AnnotationType.EXPERIMENT_PURPOSE.value,
                    AnnotationType.EXPERIMENT_STEP.value,
                    AnnotationType.METRIC.value,
                    AnnotationType.ACCEPTANCE_GATE.value,
                    AnnotationType.ENVIRONMENT.value,
                )
                for a in block_annotations
            )
            if is_declaration:
                declaration_blocks.append((block, block_annotations))

        if not declaration_blocks:
            return []

        # group declarations by experiment number / heading cluster
        groups: dict[str, list[tuple[Any, list[dict[str, Any]]]]] = {}
        for block, block_annotations in declaration_blocks:
            number = self._experiment_number(block, block_annotations)
            key = number or "|".join(block.heading_path) or block.snapshot_block_id
            groups.setdefault(key, []).append((block, block_annotations))

        candidates: list[ExperimentCandidate] = []
        for key, group in groups.items():
            first_block, first_annotations = group[0]
            number = key if EXPERIMENT_NUMBER_RE.fullmatch(key) else None
            title = self._title_for(first_block, first_annotations)
            chapter = " ".join(first_block.heading_path[:-1]) if first_block.heading_path else ""
            block_ids = [block.snapshot_block_id for block, _ in group]
            purpose = self._first_annotation(group, AnnotationType.EXPERIMENT_PURPOSE)
            steps = self._all_annotations(group, AnnotationType.EXPERIMENT_STEP)
            metrics = self._all_annotations(group, AnnotationType.METRIC)
            gates = self._all_annotations(group, AnnotationType.ACCEPTANCE_GATE)
            environment_notes = self._all_annotations(group, AnnotationType.ENVIRONMENT)
            source_file = first_block.file_path

            experiment_number = number
            experiment_id = experiment_id_for(source_id, experiment_number, title)
            dedup_key = f"{snapshot_id}|{source_file}|{key}|{title.strip().lower()}"

            missing: list[str] = []
            if not title.strip():
                missing.append("title")
            if not purpose.strip():
                missing.append("purpose")
            if not gates:
                missing.append("acceptance_gates")

            upstream = None
            status_entry = status_by_id.get(experiment_number or key)
            if status_entry is not None:
                upstream = import_upstream_status(
                    experiment_id=experiment_id,
                    raw=str(status_entry.get("raw") or ""),
                    source=status_file_path or "docs/EXPERIMENT_STATUS.md",
                    directory_exists=status_entry.get("directory_exists"),
                    deps_installable=status_entry.get("deps_installable"),
                    runnable=status_entry.get("runnable"),
                    passed=status_entry.get("passed"),
                )

            external_repository = None
            external_commit = None
            for block, _ in group:
                text_content = block.normalized_content
                for ref in external_refs:
                    if ref.referenced_by == block.snapshot_block_id:
                        external_repository = ref.repository_url
                        external_commit = ref.commit_sha
                        break
                if external_repository:
                    break

            registry_status = RegistryStatus.CANDIDATE
            risk = RiskLevel.MEDIUM if external_repository else RiskLevel.LOW
            candidates.append(
                ExperimentCandidate(
                    candidate_id=candidate_id_for(dedup_key),
                    experiment_id=experiment_id,
                    compile_run_id=compile_run_id,
                    source_snapshot_id=snapshot_id,
                    source_file=source_file,
                    title=title,
                    chapter=chapter,
                    experiment_number=experiment_number,
                    declaration_block_ids=block_ids,
                    purpose=purpose,
                    steps=steps,
                    metrics=metrics,
                    gates=gates,
                    environment_notes=environment_notes,
                    external_repository=external_repository,
                    external_commit=external_commit,
                    upstream=upstream,
                    missing_fields=missing,
                    registry_status=registry_status,
                    risk_level=risk,
                    dedup_key=dedup_key,
                    created_at=datetime.now().astimezone().replace(tzinfo=None),
                )
            )
        candidates.sort(key=lambda candidate: candidate.dedup_key)
        return candidates

    @staticmethod
    def _experiment_number(block: Any, annotations: list[dict[str, Any]]) -> str | None:
        for annotation in annotations:
            if annotation["annotation_type"] == AnnotationType.EXPERIMENT_ID.value:
                match = EXPERIMENT_NUMBER_RE.search(annotation["value"])
                if match:
                    return match.group(1)
        text = str(block.meta.get("text") or block.normalized_content)
        match = EXPERIMENT_NUMBER_RE.search(text)
        if match:
            return match.group(1)
        for heading in block.heading_path:
            match = EXPERIMENT_NUMBER_RE.search(heading)
            if match:
                return match.group(1)
        return None

    @staticmethod
    def _title_for(block: Any, annotations: list[dict[str, Any]]) -> str:
        for annotation in annotations:
            if annotation["annotation_type"] == AnnotationType.EXPERIMENT_TITLE.value:
                match = TITLE_RE.match(annotation["value"])
                return match.group(1).strip() if match else annotation["value"].strip()
        text = str(block.meta.get("text") or block.normalized_content)
        match = TITLE_RE.match(text)
        return match.group(1).strip() if match else text.strip()

    @staticmethod
    def _first_annotation(
        group: list[tuple[Any, list[dict[str, Any]]]], annotation_type: AnnotationType
    ) -> str:
        for _block, annotations in group:
            for annotation in annotations:
                if annotation["annotation_type"] == annotation_type.value:
                    return annotation["value"]
        return ""

    @staticmethod
    def _all_annotations(
        group: list[tuple[Any, list[dict[str, Any]]]], annotation_type: AnnotationType
    ) -> list[str]:
        values: list[str] = []
        for _block, annotations in group:
            for annotation in annotations:
                if annotation["annotation_type"] == annotation_type.value:
                    values.append(annotation["value"])
        return values
