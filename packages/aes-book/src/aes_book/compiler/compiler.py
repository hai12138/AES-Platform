"""BookCompiler: deterministic snapshot -> Source Block pipeline (S3)."""

from __future__ import annotations

import hashlib
import json
import uuid
from dataclasses import dataclass, field, replace
from datetime import datetime
from pathlib import Path
from typing import Any, Callable

from aes_book.compiler import blocks as blocks_mod
from aes_book.compiler.classification import classify_file
from aes_book.compiler.errors import CompileError, CompileLimitError
from aes_book.compiler.experiments import annotate_experiment_structures
from aes_book.compiler.ids import snapshot_block_id
from aes_book.compiler.model import (
    BlockAnnotation,
    BlockEdge,
    BlockType,
    CompileDiagnostic,
    CompileRun,
    CompileStatus,
    DiagnosticLevel,
    DocumentStatus,
    EdgeType,
    FileClass,
    MatchKind,
    SourceBlock,
    SourceDocument,
    SourceResource,
)
from aes_book.compiler.normalize import count_lines, normalize_text
from aes_book.compiler.parser import MarkdownParser
from aes_book.compiler.resources import resolve_resources
from aes_book.mirror import layout, scan
from aes_book.model import FileManifestEntry, SnapshotMetadata
from aes_book.policy.ai_agent_book import BookSourcePolicy
from aes_book.storage.compiler_repository import CompilerRepository
from aes_book.storage.repository import SourceRepository
from aes_core.errors import ErrorCode, SnapshotError

COMPILER_VERSION = "0.1.0"
MARKDOWN_SUFFIXES = {".md", ".markdown"}
COMPILABLE_CLASSES = {
    FileClass.BOOK_CHAPTER,
    FileClass.BOOK_AUXILIARY,
    FileClass.EXPERIMENT_STATUS,
    FileClass.EXPERIMENT_README,
    FileClass.TRANSLATION,
}


@dataclass(frozen=True)
class CompileLimits:
    max_file_bytes: int = 10 * 1024 * 1024
    max_blocks_per_file: int = 20000
    max_depth: int = 64
    max_line_length: int = 100000


@dataclass(frozen=True)
class CompileResult:
    run: CompileRun
    documents: list[SourceDocument]
    blocks: list[SourceBlock]
    edges: list[BlockEdge]
    annotations: list[BlockAnnotation]
    resources: list[SourceResource]
    diagnostics: list[CompileDiagnostic]
    mappings: list[dict[str, Any]] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "run_id": self.run.run_id,
            "snapshot_id": self.run.snapshot_id,
            "status": self.run.status.value,
            "usable": self.run.usable,
            "output_hash": self.run.output_hash,
            "block_count": self.run.block_count,
            "block_counts": self.run.block_counts,
            "file_count": self.run.file_count,
            "succeeded_file_count": self.run.succeeded_file_count,
            "failed_file_count": self.run.failed_file_count,
            "warnings": self.run.warnings,
            "errors": self.run.errors,
        }


def _sha256(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def _config_hash(compiler_version: str, parser_version: str, limits: CompileLimits) -> str:
    payload = json.dumps(
        {
            "compiler_version": compiler_version,
            "parser_version": parser_version,
            "limits": {
                "max_file_bytes": limits.max_file_bytes,
                "max_blocks_per_file": limits.max_blocks_per_file,
                "max_depth": limits.max_depth,
                "max_line_length": limits.max_line_length,
            },
        },
        sort_keys=True,
    )
    return _sha256(payload)


class BookCompiler:
    def __init__(
        self,
        sources_root: Path,
        repository: SourceRepository,
        compiler_repository: CompilerRepository,
        *,
        parser: MarkdownParser | None = None,
        policy: BookSourcePolicy | None = None,
        limits: CompileLimits | None = None,
        verifier: Callable[[str], bool] | None = None,
    ) -> None:
        self.sources_root = Path(sources_root).resolve()
        self.repository = repository
        self.compiler_repository = compiler_repository
        self.parser = parser or MarkdownParser()
        self.policy = policy or BookSourcePolicy()
        self.limits = limits or CompileLimits()
        self.verifier = verifier or self._default_verifier

    # ------------------------------------------------------------ compile
    def compile(
        self,
        snapshot: SnapshotMetadata,
        *,
        incremental: bool = True,
        full_rebuild: bool = False,
    ) -> CompileResult:
        if not self.verifier(snapshot.snapshot_id):
            raise SnapshotError(
                ErrorCode.SNAPSHOT_INTEGRITY,
                f"snapshot {snapshot.snapshot_id} failed on-disk verification; compile refused",
            )
        config_hash = _config_hash(COMPILER_VERSION, self.parser_identity(), self.limits)
        existing = self.compiler_repository.get_run_by_snapshot_config(
            snapshot.snapshot_id, COMPILER_VERSION, config_hash
        )
        if not full_rebuild and existing is not None and existing.status in (
            CompileStatus.COMPILED,
            CompileStatus.PARTIAL,
            CompileStatus.REVIEW_REQUIRED,
        ):
            return self._result_from_run(existing)
        if full_rebuild and existing is not None:
            self.compiler_repository.delete_run(existing.run_id)

        run_id = uuid.uuid4().hex
        started = _utcnow()
        input_hash = _sha256(f"{snapshot.content_hash}|{config_hash}")
        run = CompileRun(
            run_id=run_id,
            source_id=snapshot.source_id,
            snapshot_id=snapshot.snapshot_id,
            compiler_version=COMPILER_VERSION,
            parser_version=self.parser_identity(),
            config_hash=config_hash,
            status=CompileStatus.COMPILING,
            started_at=started,
            completed_at=None,
            input_hash=input_hash,
            output_hash=None,
            file_count=0,
            succeeded_file_count=0,
            failed_file_count=0,
            block_count=0,
            block_counts={},
            warnings=[],
            errors=[],
            usable=False,
            incremental=False,
            based_on_run_id=None,
        )
        self.compiler_repository.create_run(run)

        previous_run = None
        diff_changes: dict[str, Any] = {}
        if incremental and not full_rebuild:
            previous_run = self.compiler_repository.latest_run_for_source(snapshot.source_id)
            if previous_run is not None and previous_run.snapshot_id == snapshot.snapshot_id:
                previous_run = None
            if previous_run is not None:
                diff = self.repository.diff_for_snapshot(snapshot.snapshot_id)
                if diff is not None:
                    _summary, changes = diff
                    diff_changes = {change.rel_path: change for change in changes}
                    run = replace(run, incremental=True, based_on_run_id=previous_run.run_id)

        try:
            result = self._compile_files(snapshot, run, previous_run, diff_changes)
            self.compiler_repository.persist_compile(
                result.run,
                result.documents,
                result.blocks,
                result.edges,
                result.annotations,
                result.resources,
                result.diagnostics,
                result.mappings,
            )
            return result
        except Exception as exc:  # noqa: BLE001 - structured failure
            code = (
                exc.code.value
                if isinstance(getattr(exc, "code", None), ErrorCode)
                else "compile.failed"
            )
            error = {"error_code": code, "message": str(exc)}
            self.compiler_repository.update_run_status(
                run_id,
                CompileStatus.FAILED,
                completed_at=_utcnow(),
                errors=[error],
                usable=False,
            )
            raise

    def _compile_files(
        self,
        snapshot: SnapshotMetadata,
        run: CompileRun,
        previous_run: CompileRun | None,
        diff_changes: dict[str, Any],
    ) -> CompileResult:
        source_dir = layout.source_root(self.sources_root, snapshot.source_id)
        files_dir = layout.snapshot_dir(source_dir, snapshot.commit_sha) / "files"
        manifest_entries = {
            entry.rel_path: entry for entry in self.repository.snapshot_files(snapshot.snapshot_id)
        }
        external_refs = {
            ref.repository_url.rstrip("/")
            for ref in self.repository.external_references(snapshot.snapshot_id)
        }

        previous_blocks_by_file: dict[str, list[SourceBlock]] = {}
        previous_documents_by_path: dict[str, SourceDocument] = {}
        if previous_run is not None:
            for block in self.compiler_repository.get_blocks_for_run(previous_run.run_id):
                previous_blocks_by_file.setdefault(block.file_path, []).append(block)
            for doc in self.compiler_repository.get_documents(previous_run.run_id):
                previous_documents_by_path[doc.file_path] = doc

        documents: list[SourceDocument] = []
        blocks: list[SourceBlock] = []
        edges: list[BlockEdge] = []
        annotations: list[BlockAnnotation] = []
        resources: list[SourceResource] = []
        diagnostics: list[CompileDiagnostic] = []
        block_counts: dict[str, int] = {}
        succeeded = 0
        failed = 0
        order = 0

        for rel_path in sorted(manifest_entries):
            entry = manifest_entries[rel_path]
            file_class, _reason = classify_file(rel_path, entry, self.policy)
            document_id = f"doc:{run.run_id}:{hashlib.sha1(rel_path.encode()).hexdigest()}"
            order += 1

            if Path(rel_path).suffix.lower() not in MARKDOWN_SUFFIXES:
                documents.append(
                    SourceDocument(
                        document_id=document_id,
                        compile_run_id=run.run_id,
                        snapshot_id=snapshot.snapshot_id,
                        file_path=rel_path,
                        file_class=file_class,
                        file_type=entry.file_type.value,
                        sha256=entry.sha256,
                        size=entry.size,
                        line_count=0,
                        block_count=0,
                        status=DocumentStatus.SKIPPED,
                        document_order=order,
                    )
                )
                continue

            change = diff_changes.get(rel_path)
            reuse = (
                previous_run is not None
                and rel_path in previous_blocks_by_file
                and change is None
                and previous_run.compiler_version == COMPILER_VERSION
                and previous_run.parser_version == self.parser_identity()
            )

            if reuse:
                previous_doc = previous_documents_by_path.get(rel_path)
                doc_blocks, doc_edges = self._reuse_blocks(
                    previous_blocks_by_file[rel_path],
                    snapshot,
                    document_id,
                )
                blocks.extend(doc_blocks)
                edges.extend(doc_edges)
                for block in doc_blocks:
                    block_counts[block.block_type.value] = block_counts.get(block.block_type.value, 0) + 1
                documents.append(
                    SourceDocument(
                        document_id=document_id,
                        compile_run_id=run.run_id,
                        snapshot_id=snapshot.snapshot_id,
                        file_path=rel_path,
                        file_class=file_class,
                        file_type=entry.file_type.value,
                        sha256=entry.sha256,
                        size=entry.size,
                        line_count=previous_doc.line_count if previous_doc else 0,
                        block_count=len(doc_blocks),
                        status=DocumentStatus.COMPILED,
                        document_order=order,
                    )
                )
                succeeded += 1
                continue

            try:
                file_blocks, file_edges, file_annotations, file_resources, file_diagnostics, lines = (
                    self._compile_file(snapshot, run, document_id, rel_path, entry, files_dir, manifest_entries, external_refs)
                )
            except (CompileError, CompileLimitError, OSError, UnicodeDecodeError, ValueError) as exc:
                failed += 1
                documents.append(
                    SourceDocument(
                        document_id=document_id,
                        compile_run_id=run.run_id,
                        snapshot_id=snapshot.snapshot_id,
                        file_path=rel_path,
                        file_class=file_class,
                        file_type=entry.file_type.value,
                        sha256=entry.sha256,
                        size=entry.size,
                        line_count=0,
                        block_count=0,
                        status=DocumentStatus.FAILED,
                        document_order=order,
                    )
                )
                diagnostics.append(
                    CompileDiagnostic(
                        document_id=document_id,
                        block_id=None,
                        level=DiagnosticLevel.ERROR,
                        code="file-compile-failed",
                        message=str(exc),
                        line_no=None,
                        meta={"file_path": rel_path},
                    )
                )
                continue

            blocks.extend(file_blocks)
            edges.extend(file_edges)
            annotations.extend(file_annotations)
            resources.extend(file_resources)
            diagnostics.extend(file_diagnostics)
            for block in file_blocks:
                block_counts[block.block_type.value] = block_counts.get(block.block_type.value, 0) + 1
            documents.append(
                SourceDocument(
                    document_id=document_id,
                    compile_run_id=run.run_id,
                    snapshot_id=snapshot.snapshot_id,
                    file_path=rel_path,
                    file_class=file_class,
                    file_type=entry.file_type.value,
                    sha256=entry.sha256,
                    size=entry.size,
                    line_count=lines,
                    block_count=len(file_blocks),
                    status=DocumentStatus.COMPILED,
                    document_order=order,
                )
            )
            succeeded += 1

        mappings = self._build_mappings(
            snapshot,
            previous_run,
            previous_blocks_by_file,
            blocks,
            diff_changes,
        )
        output_hash = _compute_output_hash(blocks)
        status = _decide_compile_status(succeeded, failed, diagnostics)
        usable = status is CompileStatus.COMPILED

        warnings = [d for d in diagnostics if d.level is DiagnosticLevel.WARNING]
        errors = [d for d in diagnostics if d.level is DiagnosticLevel.ERROR]
        completed_run = replace(
            run,
            status=status,
            completed_at=_utcnow(),
            output_hash=output_hash,
            file_count=len(documents),
            succeeded_file_count=succeeded,
            failed_file_count=failed,
            block_count=len(blocks),
            block_counts=block_counts,
            warnings=[{"code": d.code, "message": d.message, "file": d.document_id} for d in warnings],
            errors=[{"code": d.code, "message": d.message, "file": d.document_id} for d in errors],
            usable=usable,
        )
        return CompileResult(
            run=completed_run,
            documents=documents,
            blocks=blocks,
            edges=edges,
            annotations=annotations,
            resources=resources,
            diagnostics=diagnostics,
            mappings=mappings,
        )

    def _compile_file(
        self,
        snapshot: SnapshotMetadata,
        run: CompileRun,
        document_id: str,
        rel_path: str,
        entry: FileManifestEntry,
        files_dir: Path,
        manifest_entries: dict[str, FileManifestEntry],
        external_refs: set[str],
    ) -> tuple[
        list[SourceBlock],
        list[BlockEdge],
        list[BlockAnnotation],
        list[SourceResource],
        list[CompileDiagnostic],
        int,
    ]:
        if entry.size > self.limits.max_file_bytes:
            raise CompileLimitError(
                ErrorCode.COMPILE_LIMIT,
                f"file {rel_path} exceeds max_file_bytes={self.limits.max_file_bytes}",
            )
        target = (files_dir / rel_path).resolve()
        files_root = files_dir.resolve()
        if files_root not in target.parents:
            raise CompileError(
                ErrorCode.PATH_OUTSIDE_ROOT,
                f"file path escapes snapshot root: {rel_path!r}",
            )
        if target.is_symlink():
            raise CompileError(
                ErrorCode.PATH_SYMLINK_ESCAPE,
                f"snapshot file is a symlink and will not be compiled: {rel_path!r}",
            )
        data = target.read_bytes()
        if b"\x00" in data[:4096]:
            raise CompileError(
                ErrorCode.COMPILE_INVALID,
                f"file {rel_path} contains NUL bytes (binary masquerading as markdown)",
            )
        text = data.decode("utf-8")
        if any(len(line) > self.limits.max_line_length for line in text.split("\n")):
            raise CompileLimitError(
                ErrorCode.COMPILE_LIMIT,
                f"file {rel_path} contains an over-long line",
            )
        normalized = normalize_text(text)
        lines = normalized.normalized.split("\n")
        tree = self.parser.parse(normalized.normalized)
        file_class, _reason = classify_file(rel_path, entry, self.policy)
        builder = blocks_mod.BlockBuilder(
            snapshot,
            rel_path,
            normalized.normalized,
            lines,
            max_blocks=self.limits.max_blocks_per_file,
            max_depth=self.limits.max_depth,
            from_experiment=file_class is FileClass.EXPERIMENT_README,
        )
        file_result = builder.build(tree, document_id)
        annotate_experiment_structures(file_result, file_class)
        resolved, resource_diagnostics = resolve_resources(
            file_result,
            files_dir,
            {path: entry.sha256 for path, entry in manifest_entries.items()},
            external_refs,
        )
        file_result.resources = resolved
        file_result.diagnostics.extend(resource_diagnostics)
        return (
            file_result.blocks,
            file_result.edges,
            file_result.annotations,
            file_result.resources,
            file_result.diagnostics,
            count_lines(normalized.normalized),
        )

    def _reuse_blocks(
        self,
        previous: list[SourceBlock],
        snapshot: SnapshotMetadata,
        document_id: str,
    ) -> tuple[list[SourceBlock], list[BlockEdge]]:
        ordered = sorted(previous, key=lambda block: block.ordinal)
        id_map: dict[str, str] = {}
        rebuilt: list[SourceBlock] = []
        for block in ordered:
            new_id = snapshot_block_id(
                snapshot.commit_sha, block.file_path, block.heading_path, block.ordinal
            )
            id_map[block.snapshot_block_id] = new_id
            rebuilt.append(
                replace(
                    block,
                    snapshot_block_id=new_id,
                    snapshot_id=snapshot.snapshot_id,
                    document_id=document_id,
                )
            )
        for index, block in enumerate(rebuilt):
            rebuilt[index] = replace(
                block,
                parent_block_id=id_map.get(block.parent_block_id) if block.parent_block_id else None,
                previous_block_id=(
                    rebuilt[index - 1].snapshot_block_id if index > 0 else None
                ),
                next_block_id=(
                    rebuilt[index + 1].snapshot_block_id if index + 1 < len(rebuilt) else None
                ),
            )
        edges: list[BlockEdge] = []
        for index, block in enumerate(rebuilt):
            parent_id = id_map.get(previous[index].parent_block_id) if previous[index].parent_block_id else None
            if parent_id and parent_id != block.snapshot_block_id:
                edges.append(
                    BlockEdge(
                        from_block_id=parent_id,
                        to_block_id=block.snapshot_block_id,
                        edge_type=EdgeType.PARENT,
                    )
                )
            if index + 1 < len(rebuilt):
                edges.append(
                    BlockEdge(
                        from_block_id=block.snapshot_block_id,
                        to_block_id=rebuilt[index + 1].snapshot_block_id,
                        edge_type=EdgeType.NEXT,
                    )
                )
        return rebuilt, edges

    def _build_mappings(
        self,
        snapshot: SnapshotMetadata,
        previous_run: CompileRun | None,
        previous_blocks_by_file: dict[str, list[SourceBlock]],
        current_blocks: list[SourceBlock],
        diff_changes: dict[str, Any],
    ) -> list[dict[str, Any]]:
        mappings: list[dict[str, Any]] = []
        if previous_run is None:
            for block in current_blocks:
                mappings.append(
                    {
                        "snapshot_id": snapshot.snapshot_id,
                        "block_id": block.snapshot_block_id,
                        "logical_block_id": block.logical_block_id,
                        "previous_snapshot_id": None,
                        "previous_block_id": None,
                        "match_kind": MatchKind.NEW.value,
                        "content_hash": block.content_hash,
                    }
                )
            return mappings

        prev_snapshot_id = previous_run.snapshot_id
        prev_by_logical: dict[str, SourceBlock] = {}
        prev_by_position: dict[tuple[str, int], SourceBlock] = {}
        for file_blocks in previous_blocks_by_file.values():
            for block in file_blocks:
                if block.logical_block_id:
                    prev_by_logical[block.logical_block_id] = block
                prev_by_position[(block.file_path, block.ordinal)] = block

        matched_previous: set[str] = set()
        for block in current_blocks:
            prev = prev_by_logical.get(block.logical_block_id or "")
            if prev is not None:
                matched_previous.add(prev.snapshot_block_id)
                moved = (
                    prev.ordinal != block.ordinal
                    or prev.heading_path != block.heading_path
                )
                kind = MatchKind.MOVED.value if moved else MatchKind.UNCHANGED.value
                mappings.append(
                    {
                        "snapshot_id": snapshot.snapshot_id,
                        "block_id": block.snapshot_block_id,
                        "logical_block_id": block.logical_block_id,
                        "previous_snapshot_id": prev_snapshot_id,
                        "previous_block_id": prev.snapshot_block_id,
                        "match_kind": kind,
                        "content_hash": block.content_hash,
                    }
                )
                continue
            position_prev = prev_by_position.get((block.file_path, block.ordinal))
            if position_prev is not None and position_prev.content_hash != block.content_hash:
                matched_previous.add(position_prev.snapshot_block_id)
                mappings.append(
                    {
                        "snapshot_id": snapshot.snapshot_id,
                        "block_id": block.snapshot_block_id,
                        "logical_block_id": block.logical_block_id,
                        "previous_snapshot_id": prev_snapshot_id,
                        "previous_block_id": position_prev.snapshot_block_id,
                        "match_kind": MatchKind.MODIFIED.value,
                        "content_hash": block.content_hash,
                    }
                )
                continue
            rename_prev = _find_rename_previous(block, previous_blocks_by_file, diff_changes)
            if rename_prev is not None:
                matched_previous.add(rename_prev.snapshot_block_id)
                mappings.append(
                    {
                        "snapshot_id": snapshot.snapshot_id,
                        "block_id": block.snapshot_block_id,
                        "logical_block_id": block.logical_block_id,
                        "previous_snapshot_id": prev_snapshot_id,
                        "previous_block_id": rename_prev.snapshot_block_id,
                        "match_kind": MatchKind.RENAMED.value,
                        "content_hash": block.content_hash,
                    }
                )
                continue
            mappings.append(
                {
                    "snapshot_id": snapshot.snapshot_id,
                    "block_id": block.snapshot_block_id,
                    "logical_block_id": block.logical_block_id,
                    "previous_snapshot_id": prev_snapshot_id,
                    "previous_block_id": None,
                    "match_kind": MatchKind.NEW.value,
                    "content_hash": block.content_hash,
                }
            )

        for file_path, file_blocks in previous_blocks_by_file.items():
            for block in file_blocks:
                if block.snapshot_block_id in matched_previous:
                    continue
                mappings.append(
                    {
                        "snapshot_id": snapshot.snapshot_id,
                        "block_id": None,
                        "logical_block_id": block.logical_block_id,
                        "previous_snapshot_id": prev_snapshot_id,
                        "previous_block_id": block.snapshot_block_id,
                        "match_kind": MatchKind.REMOVED.value,
                        "content_hash": block.content_hash,
                    }
                )
        return mappings

    # ------------------------------------------------------------ queries
    def _result_from_run(self, run: CompileRun) -> CompileResult:
        return CompileResult(
            run=run,
            documents=self.compiler_repository.get_documents(run.run_id),
            blocks=self.compiler_repository.get_blocks_for_run(run.run_id),
            edges=[],
            annotations=[],
            resources=[],
            diagnostics=self.compiler_repository.get_diagnostics(run.run_id),
        )

    def inspect(self, snapshot_id: str) -> CompileResult | None:
        snapshot = self.repository.get_snapshot(snapshot_id)
        if snapshot is None:
            raise CompileError(ErrorCode.COMPILE_NOT_FOUND, f"unknown snapshot {snapshot_id}")
        runs = self.compiler_repository.list_runs(snapshot_id)
        if not runs:
            return None
        return self._result_from_run(runs[-1])

    def inspect_block(self, block_id: str) -> SourceBlock | None:
        return self.compiler_repository.get_block(block_id)

    def validate(self, snapshot_id: str) -> CompileResult:
        snapshot = self.repository.get_snapshot(snapshot_id)
        if snapshot is None:
            raise CompileError(ErrorCode.COMPILE_NOT_FOUND, f"unknown snapshot {snapshot_id}")
        return self.compile(snapshot)

    def status(self, snapshot_id: str) -> CompileStatus | None:
        runs = self.compiler_repository.list_runs(snapshot_id)
        return runs[-1].status if runs else None

    def diff(
        self,
        old: str,
        new: str,
    ) -> dict[str, Any]:
        old_run = self._resolve_run(old)
        new_run = self._resolve_run(new)
        if old_run is None or new_run is None:
            raise CompileError(ErrorCode.COMPILE_NOT_FOUND, "unknown compile run or snapshot")
        old_blocks = self.compiler_repository.get_blocks_for_run(old_run.run_id)
        new_blocks = self.compiler_repository.get_blocks_for_run(new_run.run_id)
        old_by_logical = {b.logical_block_id: b for b in old_blocks if b.logical_block_id}
        new_by_logical = {b.logical_block_id: b for b in new_blocks if b.logical_block_id}
        added = sorted(set(new_by_logical) - set(old_by_logical))
        removed = sorted(set(old_by_logical) - set(new_by_logical))
        modified = sorted(
            logical
            for logical in set(old_by_logical) & set(new_by_logical)
            if old_by_logical[logical].content_hash != new_by_logical[logical].content_hash
        )
        unchanged = len(set(old_by_logical) & set(new_by_logical)) - len(modified)
        return {
            "old_run": old_run.run_id,
            "new_run": new_run.run_id,
            "old_snapshot": old_run.snapshot_id,
            "new_snapshot": new_run.snapshot_id,
            "added": added,
            "removed": removed,
            "modified": modified,
            "unchanged": unchanged,
        }

    def _resolve_run(self, value: str) -> CompileRun | None:
        run = self.compiler_repository.get_run(value)
        if run is not None:
            return run
        runs = self.compiler_repository.list_runs(value)
        return runs[-1] if runs else None

    # ------------------------------------------------------------ helpers
    def parser_identity(self) -> str:
        return self.parser.VERSION if hasattr(self.parser, "VERSION") else "unknown"

    def _default_verifier(self, snapshot_id: str) -> bool:
        snapshot = self.repository.get_snapshot(snapshot_id)
        if snapshot is None:
            return False
        source_dir = layout.source_root(self.sources_root, snapshot.source_id)
        final_dir = layout.snapshot_dir(source_dir, snapshot.commit_sha)
        if not final_dir.exists():
            return False
        entries = scan.scan_snapshot_tree(final_dir / "files", self.policy)
        return scan.content_hash(entries) == snapshot.content_hash


def _compute_output_hash(blocks: list[SourceBlock]) -> str:
    digest = hashlib.sha256()
    for block in sorted(blocks, key=lambda b: (b.file_path, b.ordinal)):
        digest.update(
            f"{block.snapshot_block_id}\n{block.block_type.value}\n{block.content_hash}\n"
            f"{block.ordinal}\n{block.file_path}\n".encode("utf-8")
        )
    return digest.hexdigest()


def _decide_compile_status(
    succeeded: int,
    failed: int,
    diagnostics: list[CompileDiagnostic],
) -> CompileStatus:
    compiled_markdown = succeeded + failed
    if compiled_markdown > 0 and succeeded == 0:
        return CompileStatus.FAILED
    if failed > 0:
        return CompileStatus.PARTIAL
    if any(d.level is DiagnosticLevel.REVIEW_REQUIRED for d in diagnostics):
        return CompileStatus.REVIEW_REQUIRED
    return CompileStatus.COMPILED


def _find_rename_previous(
    block: SourceBlock,
    previous_blocks_by_file: dict[str, list[SourceBlock]],
    diff_changes: dict[str, Any],
) -> SourceBlock | None:
    change = diff_changes.get(block.file_path)
    if change is None or change.change_kind.value != "RENAMED":
        return None
    old_path = change.from_rel_path
    for previous in previous_blocks_by_file.get(old_path, []):
        if (
            previous.block_type is block.block_type
            and previous.content_hash == block.content_hash
            and previous.heading_path == block.heading_path
        ):
            return previous
    return None


def _utcnow() -> datetime:
    return datetime.now().astimezone().replace(tzinfo=None)
