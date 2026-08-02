"""Book Compiler domain model (S3)."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any


class FileClass(str, Enum):
    BOOK_CHAPTER = "BOOK_CHAPTER"
    BOOK_AUXILIARY = "BOOK_AUXILIARY"
    EXPERIMENT_STATUS = "EXPERIMENT_STATUS"
    EXPERIMENT_README = "EXPERIMENT_README"
    CODE = "CODE"
    CONFIGURATION = "CONFIGURATION"
    IMAGE = "IMAGE"
    DIAGRAM = "DIAGRAM"
    LICENSE = "LICENSE"
    NOTICE = "NOTICE"
    TRANSLATION = "TRANSLATION"
    GENERATED = "GENERATED"
    UNKNOWN = "UNKNOWN"


class BlockType(str, Enum):
    # Frozen values (source-block.schema.yaml v1.0, ADR-0002 keeps them).
    HEADING = "HEADING"
    PARAGRAPH = "PARAGRAPH"
    LIST = "LIST"
    TABLE = "TABLE"
    CODE_BLOCK = "CODE_BLOCK"
    QUOTE = "QUOTE"
    LINK = "LINK"
    IMAGE_REFERENCE = "IMAGE_REFERENCE"
    SVG = "SVG"
    FORMULA = "FORMULA"
    FOOTNOTE = "FOOTNOTE"
    EXPERIMENT_DESCRIPTION = "EXPERIMENT_DESCRIPTION"
    EXTERNAL_REPOSITORY_MAP = "EXTERNAL_REPOSITORY_MAP"
    OTHER = "OTHER"
    # Extended values (ADR-0002 v1.1).
    DOCUMENT = "DOCUMENT"
    FRONT_MATTER = "FRONT_MATTER"
    SECTION = "SECTION"
    LIST_ITEM = "LIST_ITEM"
    TABLE_ROW = "TABLE_ROW"
    HTML_BLOCK = "HTML_BLOCK"
    EXPERIMENT_DECLARATION = "EXPERIMENT_DECLARATION"
    EXPERIMENT_STEP = "EXPERIMENT_STEP"
    METRIC_DECLARATION = "METRIC_DECLARATION"
    LICENSE_REFERENCE = "LICENSE_REFERENCE"
    LINK_REFERENCE = "LINK_REFERENCE"
    EXTERNAL_REPOSITORY_REFERENCE = "EXTERNAL_REPOSITORY_REFERENCE"
    UNKNOWN_BLOCK = "UNKNOWN_BLOCK"


class CompileStatus(str, Enum):
    PENDING = "PENDING"
    COMPILING = "COMPILING"
    COMPILED = "COMPILED"
    PARTIAL = "PARTIAL"
    REVIEW_REQUIRED = "REVIEW_REQUIRED"
    FAILED = "FAILED"
    SUPERSEDED = "SUPERSEDED"


class DocumentStatus(str, Enum):
    COMPILED = "COMPILED"
    FAILED = "FAILED"
    SKIPPED = "SKIPPED"


class DiagnosticLevel(str, Enum):
    WARNING = "WARNING"
    ERROR = "ERROR"
    REVIEW_REQUIRED = "REVIEW_REQUIRED"


class EdgeType(str, Enum):
    NEXT = "NEXT"
    PARENT = "PARENT"
    CHILD = "CHILD"
    CONTAINS = "CONTAINS"
    REFERENCES = "REFERENCES"
    REFERENCES_EXTERNAL = "REFERENCES_EXTERNAL"


class AnnotationType(str, Enum):
    EXPERIMENT_TITLE = "EXPERIMENT_TITLE"
    EXPERIMENT_ID = "EXPERIMENT_ID"
    EXPERIMENT_PURPOSE = "EXPERIMENT_PURPOSE"
    EXPERIMENT_STEP = "EXPERIMENT_STEP"
    ENVIRONMENT = "ENVIRONMENT"
    METRIC = "METRIC"
    ACCEPTANCE_GATE = "ACCEPTANCE_GATE"
    EXTERNAL_REPOSITORY = "EXTERNAL_REPOSITORY"
    STATUS_NOTE = "STATUS_NOTE"
    UNKNOWN_EXTENSION = "UNKNOWN_EXTENSION"


class MatchKind(str, Enum):
    UNCHANGED = "UNCHANGED"
    MODIFIED = "MODIFIED"
    MOVED = "MOVED"
    RENAMED = "RENAMED"
    NEW = "NEW"
    REMOVED = "REMOVED"


@dataclass(frozen=True)
class SourceDocument:
    document_id: str
    compile_run_id: str
    snapshot_id: str
    file_path: str
    file_class: FileClass
    file_type: str
    sha256: str
    size: int
    line_count: int
    block_count: int
    status: DocumentStatus
    document_order: int


@dataclass(frozen=True)
class SourceBlock:
    snapshot_block_id: str
    snapshot_id: str
    document_id: str
    file_path: str
    logical_block_id: str | None
    block_type: BlockType
    ordinal: int
    heading_path: list[str]
    parent_block_id: str | None
    previous_block_id: str | None
    next_block_id: str | None
    start_line: int
    end_line: int
    start_col: int
    end_col: int
    ast_path: list[str]
    raw_content: str
    normalized_content: str
    raw_content_hash: str
    content_hash: str
    language: str | None = None
    meta: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class BlockEdge:
    from_block_id: str
    to_block_id: str
    edge_type: EdgeType


@dataclass(frozen=True)
class BlockAnnotation:
    block_id: str
    annotation_type: AnnotationType
    value: str
    line_no: int | None
    meta: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class SourceResource:
    referenced_by_block_id: str
    resource_path: str
    kind: str
    target_type: str
    exists: bool
    inside_snapshot: bool
    is_remote: bool
    referenced_raw: str
    meta: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class CompileDiagnostic:
    document_id: str | None
    block_id: str | None
    level: DiagnosticLevel
    code: str
    message: str
    line_no: int | None
    meta: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class CompileRun:
    run_id: str
    source_id: str
    snapshot_id: str
    compiler_version: str
    parser_version: str
    config_hash: str
    status: CompileStatus
    started_at: datetime
    completed_at: datetime | None
    input_hash: str
    output_hash: str | None
    file_count: int
    succeeded_file_count: int
    failed_file_count: int
    block_count: int
    block_counts: dict[str, int]
    warnings: list[dict[str, Any]]
    errors: list[dict[str, Any]]
    usable: bool
    incremental: bool
    based_on_run_id: str | None
