"""Experiment structure recognition stays at annotation level."""

from __future__ import annotations

from tests.unit.test_blocks import compile_text
from aes_book.compiler.experiments import annotate_experiment_structures
from aes_book.compiler.model import AnnotationType, FileClass


def _annotations(text: str, file_class: FileClass = FileClass.EXPERIMENT_README):
    result = compile_text(text, file_path="chapter1/context/README.md")
    annotate_experiment_structures(result, file_class)
    return result


def test_experiment_id_and_title_annotated() -> None:
    result = _annotations("# 实验 1-1 context\n\n实验目的：验证上下文窗口。\n")
    types = {annotation.annotation_type for annotation in result.annotations}
    assert AnnotationType.EXPERIMENT_ID in types
    assert AnnotationType.EXPERIMENT_TITLE in types
    assert AnnotationType.EXPERIMENT_PURPOSE in types


def test_steps_and_metrics_annotated() -> None:
    result = _annotations(
        "# 实验 1-1\n\n## 步骤\n\n1. 安装依赖\n2. 运行脚本\n\n评估指标：准确率。\n"
    )
    types = {annotation.annotation_type for annotation in result.annotations}
    assert AnnotationType.EXPERIMENT_STEP in types
    assert AnnotationType.METRIC in types


def test_environment_and_acceptance_gate() -> None:
    result = _annotations(
        "# 实验 2-3\n\n环境：Python 3.10+，uv。\n\n验收门禁：全部用例通过。\n"
    )
    types = {annotation.annotation_type for annotation in result.annotations}
    assert AnnotationType.ENVIRONMENT in types
    assert AnnotationType.ACCEPTANCE_GATE in types


def test_no_success_judgment_is_made() -> None:
    result = _annotations(
        "# 实验 1-1\n\n状态：未通过（目录存在）。\n"
    )
    # The status text is registered as content only; no "passed" verdict exists
    # in S3 annotations.
    verdict_types = {AnnotationType.METRIC, AnnotationType.ACCEPTANCE_GATE}
    assert not (verdict_types & {a.annotation_type for a in result.annotations})


def test_upgraded_block_types() -> None:
    result = _annotations("# 实验 1-1\n\n1. 第一步\n2. 第二步\n")
    types = {block.block_type.value for block in result.blocks}
    assert "EXPERIMENT_DECLARATION" in types
    assert "EXPERIMENT_STEP" in types


def test_nested_chapter_experiment_scope() -> None:
    """Experiments nested under chapter headings are still experiment scope."""
    result = _annotations(
        "# 第 4 章\n\n## 4.1 记忆实验\n\n### 实验 4-1\n\n"
        "环境：Python 3.12。\n\n验收门禁：恢复率不低于 0.8。\n",
        file_class=FileClass.BOOK_CHAPTER,
    )
    types = {annotation.annotation_type for annotation in result.annotations}
    assert AnnotationType.ENVIRONMENT in types
    assert AnnotationType.ACCEPTANCE_GATE in types
