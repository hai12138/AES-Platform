"""Deterministic experiment structure recognition (annotation level only).

No experiment success/failure judgment is made in S3; these are source-layer
annotations consumed by S5 Experiment Registry.
"""

from __future__ import annotations

import re
from dataclasses import replace

from aes_book.compiler.blocks import FileCompileResult
from aes_book.compiler.model import (
    AnnotationType,
    BlockAnnotation,
    BlockType,
    CompileDiagnostic,
    DiagnosticLevel,
    FileClass,
)

EXPERIMENT_ID_RE = re.compile(r"\b\d+-\d+\b")
EXPERIMENT_HEADING_RE = re.compile(r"^实验\s*\d+-\d+", re.IGNORECASE)
# Unanchored variant: an experiment heading nested under chapter headings
# ("第 4 章 / 4.1 / 实验 4-1") must still mark its section as experiment scope.
EXPERIMENT_PATH_RE = re.compile(r"实验\s*\d+-\d+", re.IGNORECASE)
STEP_MARKER_RE = re.compile(r"^(\d+[.、)]\s*|步骤\s*\d*|step\s*\d*)", re.IGNORECASE)
METRIC_RE = re.compile(r"指标|评估指标|metrics|准确率|召回率|通过率|正确率", re.IGNORECASE)
ENVIRONMENT_RE = re.compile(r"环境|依赖|requirements|安装|python\s*3|uv sync|pip install", re.IGNORECASE)
ACCEPTANCE_RE = re.compile(r"验收|门禁|acceptance|pass gate", re.IGNORECASE)
PURPOSE_RE = re.compile(r"实验目的|实验简介|实验概述|实验说明|目的\s*[:：]", re.IGNORECASE)


def annotate_experiment_structures(
    file_result: FileCompileResult,
    document_class: FileClass,
) -> None:
    """Add annotations and upgrade matching blocks to declaration types."""
    if document_class not in (
        FileClass.BOOK_CHAPTER,
        FileClass.EXPERIMENT_README,
        FileClass.EXPERIMENT_STATUS,
        FileClass.BOOK_AUXILIARY,
    ):
        return

    upgraded: dict[str, BlockType] = {}
    for block in file_result.blocks:
        text = (
            str(block.meta.get("text") or block.normalized_content)
            if block.block_type is BlockType.HEADING
            else block.normalized_content
        )
        heading = " ".join(block.heading_path)
        under_experiment = bool(EXPERIMENT_PATH_RE.search(heading))

        for match in EXPERIMENT_ID_RE.finditer(text):
            if block.block_type is BlockType.HEADING or block.block_type is BlockType.PARAGRAPH:
                file_result.annotations.append(
                    BlockAnnotation(
                        block_id=block.snapshot_block_id,
                        annotation_type=AnnotationType.EXPERIMENT_ID,
                        value=match.group(0),
                        line_no=block.start_line,
                        meta={"span": list(match.span())},
                    )
                )

        if block.block_type is BlockType.HEADING and EXPERIMENT_HEADING_RE.match(text):
            file_result.annotations.append(
                BlockAnnotation(
                    block_id=block.snapshot_block_id,
                    annotation_type=AnnotationType.EXPERIMENT_TITLE,
                    value=text,
                    line_no=block.start_line,
                )
            )
            upgraded[block.snapshot_block_id] = BlockType.EXPERIMENT_DECLARATION

        if block.block_type is BlockType.PARAGRAPH and PURPOSE_RE.search(text):
            file_result.annotations.append(
                BlockAnnotation(
                    block_id=block.snapshot_block_id,
                    annotation_type=AnnotationType.EXPERIMENT_PURPOSE,
                    value=text[:500],
                    line_no=block.start_line,
                )
            )
            upgraded.setdefault(block.snapshot_block_id, BlockType.EXPERIMENT_DECLARATION)

        if block.block_type in (BlockType.LIST_ITEM, BlockType.PARAGRAPH) and (
            STEP_MARKER_RE.match(text) and (under_experiment or document_class is FileClass.EXPERIMENT_README)
        ):
            file_result.annotations.append(
                BlockAnnotation(
                    block_id=block.snapshot_block_id,
                    annotation_type=AnnotationType.EXPERIMENT_STEP,
                    value=text[:500],
                    line_no=block.start_line,
                )
            )
            upgraded.setdefault(block.snapshot_block_id, BlockType.EXPERIMENT_STEP)

        if METRIC_RE.search(text) and (under_experiment or document_class is FileClass.EXPERIMENT_README):
            file_result.annotations.append(
                BlockAnnotation(
                    block_id=block.snapshot_block_id,
                    annotation_type=AnnotationType.METRIC,
                    value=text[:500],
                    line_no=block.start_line,
                )
            )
            upgraded.setdefault(block.snapshot_block_id, BlockType.METRIC_DECLARATION)

        if ENVIRONMENT_RE.search(text) and under_experiment:
            file_result.annotations.append(
                BlockAnnotation(
                    block_id=block.snapshot_block_id,
                    annotation_type=AnnotationType.ENVIRONMENT,
                    value=text[:500],
                    line_no=block.start_line,
                )
            )

        if ACCEPTANCE_RE.search(text) and under_experiment:
            file_result.annotations.append(
                BlockAnnotation(
                    block_id=block.snapshot_block_id,
                    annotation_type=AnnotationType.ACCEPTANCE_GATE,
                    value=text[:500],
                    line_no=block.start_line,
                )
            )

    for index, block in enumerate(file_result.blocks):
        new_type = upgraded.get(block.snapshot_block_id)
        if new_type is not None and new_type is not block.block_type:
            file_result.blocks[index] = replace(block, block_type=new_type)

    _detect_unknown_extensions(file_result)


def _detect_unknown_extensions(file_result: FileCompileResult) -> None:
    for block in file_result.blocks:
        if block.block_type is BlockType.UNKNOWN_BLOCK:
            file_result.diagnostics.append(
                CompileDiagnostic(
                    document_id=None,
                    block_id=block.snapshot_block_id,
                    level=DiagnosticLevel.REVIEW_REQUIRED,
                    code="unknown-extension",
                    message="markdown extension could not be fully interpreted; raw content preserved",
                    line_no=block.start_line,
                    meta={"token_type": block.meta.get("token_type")},
                )
            )
