"""Persistence for Book Compiler runs (S3)."""

from __future__ import annotations

import json
import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import select, update

from aes_book.compiler.model import (
    BlockAnnotation,
    BlockEdge,
    BlockType,
    CompileDiagnostic,
    CompileRun,
    CompileStatus,
    DiagnosticLevel,
    DocumentStatus,
    FileClass,
    SourceBlock,
    SourceDocument,
    SourceResource,
)
from aes_book.storage.compiler_models import (
    BlockIdentityMappingModel,
    CompileDiagnosticModel,
    CompileRunModel,
    SourceBlockAnnotationModel,
    SourceBlockEdgeModel,
    SourceBlockModel,
    SourceDocumentModel,
    SourceResourceModel,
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


def _run_from_model(row: CompileRunModel) -> CompileRun:
    return CompileRun(
        run_id=row.id,
        source_id=row.source_id,
        snapshot_id=row.snapshot_id,
        compiler_version=row.compiler_version,
        parser_version=row.parser_version,
        config_hash=row.config_hash,
        status=CompileStatus(row.status),
        started_at=row.started_at,
        completed_at=row.completed_at,
        input_hash=row.input_hash,
        output_hash=row.output_hash,
        file_count=row.file_count,
        succeeded_file_count=row.succeeded_file_count,
        failed_file_count=row.failed_file_count,
        block_count=row.block_count,
        block_counts=_loads(row.block_counts, {}),
        warnings=_loads(row.warnings, []),
        errors=_loads(row.errors, []),
        usable=row.usable,
        incremental=row.incremental,
        based_on_run_id=row.based_on_run_id,
    )


class CompilerRepository:
    def __init__(self, handle: StorageHandle) -> None:
        self.handle = handle

    # ---- runs ----
    def create_run(self, run: CompileRun) -> None:
        with self.handle.session() as session:
            session.add(
                CompileRunModel(
                    id=run.run_id,
                    source_id=run.source_id,
                    snapshot_id=run.snapshot_id,
                    compiler_version=run.compiler_version,
                    parser_version=run.parser_version,
                    config_hash=run.config_hash,
                    status=run.status.value,
                    started_at=run.started_at,
                    completed_at=run.completed_at,
                    input_hash=run.input_hash,
                    output_hash=run.output_hash,
                    file_count=run.file_count,
                    succeeded_file_count=run.succeeded_file_count,
                    failed_file_count=run.failed_file_count,
                    block_count=run.block_count,
                    block_counts=_dumps(run.block_counts),
                    warnings=_dumps(run.warnings),
                    errors=_dumps(run.errors),
                    usable=run.usable,
                    incremental=run.incremental,
                    based_on_run_id=run.based_on_run_id,
                    created_at=_now(),
                )
            )

    def update_run_status(
        self,
        run_id: str,
        status: CompileStatus,
        *,
        completed_at: datetime | None = None,
        output_hash: str | None = None,
        file_count: int | None = None,
        succeeded_file_count: int | None = None,
        failed_file_count: int | None = None,
        block_count: int | None = None,
        block_counts: dict[str, int] | None = None,
        warnings: list[dict[str, Any]] | None = None,
        errors: list[dict[str, Any]] | None = None,
        usable: bool | None = None,
    ) -> None:
        values: dict[str, Any] = {"status": status.value}
        if completed_at is not None:
            values["completed_at"] = completed_at
        if output_hash is not None:
            values["output_hash"] = output_hash
        if file_count is not None:
            values["file_count"] = file_count
        if succeeded_file_count is not None:
            values["succeeded_file_count"] = succeeded_file_count
        if failed_file_count is not None:
            values["failed_file_count"] = failed_file_count
        if block_count is not None:
            values["block_count"] = block_count
        if block_counts is not None:
            values["block_counts"] = _dumps(block_counts)
        if warnings is not None:
            values["warnings"] = _dumps(warnings)
        if errors is not None:
            values["errors"] = _dumps(errors)
        if usable is not None:
            values["usable"] = usable
        with self.handle.session() as session:
            session.execute(
                update(CompileRunModel).where(CompileRunModel.id == run_id).values(**values)
            )

    def get_run(self, run_id: str) -> CompileRun | None:
        with self.handle.session() as session:
            row = session.get(CompileRunModel, run_id)
            return _run_from_model(row) if row else None

    def delete_run(self, run_id: str) -> None:
        """Remove a run and its cascade rows (used by --full-rebuild)."""
        with self.handle.session() as session:
            row = session.get(CompileRunModel, run_id)
            if row is not None:
                session.delete(row)

    def get_run_by_snapshot_config(
        self,
        snapshot_id: str,
        compiler_version: str,
        config_hash: str,
    ) -> CompileRun | None:
        with self.handle.session() as session:
            row = session.scalar(
                select(CompileRunModel).where(
                    CompileRunModel.snapshot_id == snapshot_id,
                    CompileRunModel.compiler_version == compiler_version,
                    CompileRunModel.config_hash == config_hash,
                )
            )
            return _run_from_model(row) if row else None

    def list_runs(self, snapshot_id: str) -> list[CompileRun]:
        with self.handle.session() as session:
            rows = session.scalars(
                select(CompileRunModel)
                .where(CompileRunModel.snapshot_id == snapshot_id)
                .order_by(CompileRunModel.started_at)
            ).all()
            return [_run_from_model(row) for row in rows]

    def latest_run_for_source(self, source_id: str) -> CompileRun | None:
        with self.handle.session() as session:
            row = session.scalar(
                select(CompileRunModel)
                .where(
                    CompileRunModel.source_id == source_id,
                    CompileRunModel.status.in_(["COMPILED", "PARTIAL", "REVIEW_REQUIRED"]),
                )
                .order_by(CompileRunModel.completed_at.desc())
            )
            return _run_from_model(row) if row else None

    def latest_run_before_snapshot(self, source_id: str, snapshot_id: str) -> CompileRun | None:
        with self.handle.session() as session:
            row = session.scalar(
                select(CompileRunModel)
                .where(
                    CompileRunModel.source_id == source_id,
                    CompileRunModel.snapshot_id != snapshot_id,
                    CompileRunModel.status.in_(["COMPILED", "PARTIAL", "REVIEW_REQUIRED"]),
                )
                .order_by(CompileRunModel.completed_at.desc())
            )
            return _run_from_model(row) if row else None

    # ---- documents & blocks ----
    def get_documents(self, run_id: str) -> list[SourceDocument]:
        with self.handle.session() as session:
            rows = session.scalars(
                select(SourceDocumentModel)
                .where(SourceDocumentModel.compile_run_id == run_id)
                .order_by(SourceDocumentModel.document_order)
            ).all()
            return [
                SourceDocument(
                    document_id=row.id,
                    compile_run_id=row.compile_run_id,
                    snapshot_id=row.snapshot_id,
                    file_path=row.file_path,
                    file_class=FileClass(row.file_class),
                    file_type=row.file_type,
                    sha256=row.sha256,
                    size=row.size,
                    line_count=row.line_count,
                    block_count=row.block_count,
                    status=DocumentStatus(row.status),
                    document_order=row.document_order,
                )
                for row in rows
            ]

    def get_blocks_for_run(self, run_id: str) -> list[SourceBlock]:
        with self.handle.session() as session:
            rows = session.scalars(
                select(SourceBlockModel)
                .where(SourceBlockModel.compile_run_id == run_id)
                .order_by(SourceBlockModel.ordinal)
            ).all()
            return [_block_from_model(row) for row in rows]

    def get_blocks_for_document(self, run_id: str, document_id: str) -> list[SourceBlock]:
        with self.handle.session() as session:
            rows = session.scalars(
                select(SourceBlockModel)
                .where(
                    SourceBlockModel.compile_run_id == run_id,
                    SourceBlockModel.document_id == document_id,
                )
                .order_by(SourceBlockModel.ordinal)
            ).all()
            return [_block_from_model(row) for row in rows]

    def get_block(self, block_id: str) -> SourceBlock | None:
        with self.handle.session() as session:
            row = session.get(SourceBlockModel, block_id)
            return _block_from_model(row) if row else None

    # ---- diagnostics ----
    def get_diagnostics(self, run_id: str) -> list[CompileDiagnostic]:
        with self.handle.session() as session:
            rows = session.scalars(
                select(CompileDiagnosticModel)
                .where(CompileDiagnosticModel.compile_run_id == run_id)
                .order_by(CompileDiagnosticModel.id)
            ).all()
            return [
                CompileDiagnostic(
                    document_id=row.document_id,
                    block_id=row.block_id,
                    level=DiagnosticLevel(row.level),
                    code=row.code,
                    message=row.message,
                    line_no=row.line_no,
                    meta=_loads(row.meta, {}),
                )
                for row in rows
            ]

    # ---- persist one transaction ----
    def persist_compile(
        self,
        run: CompileRun,
        documents: list[SourceDocument],
        blocks: list[SourceBlock],
        edges: list[BlockEdge],
        annotations: list[BlockAnnotation],
        resources: list[SourceResource],
        diagnostics: list[CompileDiagnostic],
        mappings: list[dict[str, Any]],
    ) -> None:
        with self.handle.session() as session:
            run_row = session.get(CompileRunModel, run.run_id)
            if run_row is None:
                session.add(
                    CompileRunModel(
                        id=run.run_id,
                        source_id=run.source_id,
                        snapshot_id=run.snapshot_id,
                        compiler_version=run.compiler_version,
                        parser_version=run.parser_version,
                        config_hash=run.config_hash,
                        status=run.status.value,
                        started_at=run.started_at,
                        completed_at=run.completed_at,
                        input_hash=run.input_hash,
                        output_hash=run.output_hash,
                        file_count=run.file_count,
                        succeeded_file_count=run.succeeded_file_count,
                        failed_file_count=run.failed_file_count,
                        block_count=run.block_count,
                        block_counts=_dumps(run.block_counts),
                        warnings=_dumps(run.warnings),
                        errors=_dumps(run.errors),
                        usable=run.usable,
                        incremental=run.incremental,
                        based_on_run_id=run.based_on_run_id,
                        created_at=_now(),
                    )
                )
            else:
                run_row.status = run.status.value
                run_row.completed_at = run.completed_at
                run_row.output_hash = run.output_hash
                run_row.file_count = run.file_count
                run_row.succeeded_file_count = run.succeeded_file_count
                run_row.failed_file_count = run.failed_file_count
                run_row.block_count = run.block_count
                run_row.block_counts = _dumps(run.block_counts)
                run_row.warnings = _dumps(run.warnings)
                run_row.errors = _dumps(run.errors)
                run_row.usable = run.usable
                run_row.incremental = run.incremental
                run_row.based_on_run_id = run.based_on_run_id
            session.flush()

            documents_by_id: dict[str, SourceDocumentModel] = {}
            for doc in documents:
                model = SourceDocumentModel(
                    id=doc.document_id,
                    compile_run_id=doc.compile_run_id,
                    snapshot_id=doc.snapshot_id,
                    file_path=doc.file_path,
                    file_class=doc.file_class.value,
                    file_type=doc.file_type,
                    sha256=doc.sha256,
                    size=doc.size,
                    line_count=doc.line_count,
                    block_count=doc.block_count,
                    status=doc.status.value,
                    document_order=doc.document_order,
                )
                session.add(model)
                documents_by_id[doc.document_id] = model
            session.flush()

            for block in blocks:
                session.add(
                    SourceBlockModel(
                        id=block.snapshot_block_id,
                        compile_run_id=run.run_id,
                        snapshot_id=block.snapshot_id,
                        file_path=block.file_path,
                        document_id=block.document_id,
                        logical_block_id=block.logical_block_id,
                        block_type=block.block_type.value,
                        ordinal=block.ordinal,
                        heading_path=_dumps(block.heading_path),
                        parent_block_id=block.parent_block_id,
                        previous_block_id=block.previous_block_id,
                        next_block_id=block.next_block_id,
                        start_line=block.start_line,
                        end_line=block.end_line,
                        start_col=block.start_col,
                        end_col=block.end_col,
                        ast_path=_dumps(block.ast_path),
                        raw_content=block.raw_content,
                        normalized_content=block.normalized_content,
                        raw_content_hash=block.raw_content_hash,
                        content_hash=block.content_hash,
                        language=block.language,
                        meta=_dumps(block.meta),
                    )
                )
            session.flush()

            for edge in edges:
                session.add(
                    SourceBlockEdgeModel(
                        id=f"edge:{edge.from_block_id}:{edge.to_block_id}:{edge.edge_type.value}",
                        compile_run_id=run.run_id,
                        snapshot_id=run.snapshot_id,
                        from_block_id=edge.from_block_id,
                        to_block_id=edge.to_block_id,
                        edge_type=edge.edge_type.value,
                    )
                )
            for annotation in annotations:
                session.add(
                    SourceBlockAnnotationModel(
                        id=f"ann:{uuid.uuid4().hex}",
                        compile_run_id=run.run_id,
                        block_id=annotation.block_id,
                        annotation_type=annotation.annotation_type.value,
                        value=annotation.value,
                        line_no=annotation.line_no,
                        meta=_dumps(annotation.meta),
                    )
                )
            for resource in resources:
                session.add(
                    SourceResourceModel(
                        id=f"res:{uuid.uuid4().hex}",
                        compile_run_id=run.run_id,
                        snapshot_id=run.snapshot_id,
                        referenced_by_block_id=resource.referenced_by_block_id,
                        resource_path=resource.resource_path,
                        kind=resource.kind,
                        target_type=resource.target_type,
                        exists=resource.exists,
                        inside_snapshot=resource.inside_snapshot,
                        is_remote=resource.is_remote,
                        referenced_raw=resource.referenced_raw,
                        meta=_dumps(resource.meta),
                    )
                )
            for diagnostic in diagnostics:
                session.add(
                    CompileDiagnosticModel(
                        id=f"diag:{uuid.uuid4().hex}",
                        compile_run_id=run.run_id,
                        document_id=diagnostic.document_id,
                        block_id=diagnostic.block_id,
                        level=diagnostic.level.value,
                        code=diagnostic.code,
                        message=diagnostic.message,
                        line_no=diagnostic.line_no,
                        meta=_dumps(diagnostic.meta),
                    )
                )
            for mapping in mappings:
                session.add(
                    BlockIdentityMappingModel(
                        id=f"map:{uuid.uuid4().hex}",
                        snapshot_id=mapping["snapshot_id"],
                        block_id=mapping.get("block_id"),
                        logical_block_id=mapping.get("logical_block_id"),
                        previous_snapshot_id=mapping.get("previous_snapshot_id"),
                        previous_block_id=mapping.get("previous_block_id"),
                        match_kind=mapping["match_kind"],
                        content_hash=mapping.get("content_hash"),
                    )
                )


def _block_from_model(row: SourceBlockModel) -> SourceBlock:
    return SourceBlock(
        snapshot_block_id=row.id,
        snapshot_id=row.snapshot_id,
        document_id=row.document_id,
        file_path=row.file_path,
        logical_block_id=row.logical_block_id,
        block_type=BlockType(row.block_type),
        ordinal=row.ordinal,
        heading_path=_loads(row.heading_path, []),
        parent_block_id=row.parent_block_id,
        previous_block_id=row.previous_block_id,
        next_block_id=row.next_block_id,
        start_line=row.start_line,
        end_line=row.end_line,
        start_col=row.start_col,
        end_col=row.end_col,
        ast_path=_loads(row.ast_path, []),
        raw_content=row.raw_content,
        normalized_content=row.normalized_content,
        raw_content_hash=row.raw_content_hash,
        content_hash=row.content_hash,
        language=row.language,
        meta=_loads(row.meta, {}),
    )
