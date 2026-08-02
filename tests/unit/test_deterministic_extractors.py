"""Deterministic extractor coverage for all 13 atom types."""

from __future__ import annotations

from aes_knowledge.context import BlockIndex, ContextAssembler
from aes_knowledge.extractors.deterministic import (
    AntiPatternExtractor,
    ChecklistExtractor,
    ConceptExtractor,
    ConstraintExtractor,
    DecisionGuideExtractor,
    EvidenceClaimExtractor,
    ExperimentClaimExtractor,
    FailureModeExtractor,
    MetricExtractor,
    OpenQuestionExtractor,
    PatternExtractor,
    PrincipleExtractor,
    ProcedureExtractor,
)
from aes_knowledge.model import KnowledgeType


def _context(text: str, *, heading: list[str] | None = None, block_type: str = "PARAGRAPH"):
    block = {
        "id": "block1",
        "document_id": "doc1",
        "compile_run_id": "run1",
        "snapshot_id": "snap1",
        "file_path": "book/ch1.md",
        "block_type": block_type,
        "ordinal": 1,
        "heading_path": heading or ["第 1 章"],
        "logical_block_id": "L1",
        "content_hash": "h1",
        "raw_content": text,
        "normalized_content": text,
        "start_line": 1,
        "end_line": 1,
        "meta": {},
    }
    index = BlockIndex.build([block], [])
    return ContextAssembler().assemble(block, index)


def test_concept_definition() -> None:
    result = ConceptExtractor().extract(_context("**上下文窗口**是指 Agent 单次决策可用的信息总量。"))
    assert len(result) == 1
    assert result[0].atom_type is KnowledgeType.CONCEPT
    assert "上下文窗口" in result[0].title


def test_principle() -> None:
    result = PrincipleExtractor().extract(_context("Agent 开发应当遵循最小上下文原则。"))
    assert result and result[0].atom_type is KnowledgeType.PRINCIPLE


def test_pattern_and_antipattern() -> None:
    pattern = PatternExtractor().extract(
        _context("优点：降低重复调用。限制：占用窗口。", heading=["记忆模式 Pattern"])
    )
    anti = AntiPatternExtractor().extract(
        _context("缺点：无限拼接历史导致退化。", heading=["反模式 Anti-Pattern"])
    )
    assert pattern and pattern[0].atom_type is KnowledgeType.PATTERN
    assert anti and anti[0].atom_type is KnowledgeType.ANTI_PATTERN


def test_decision_guide() -> None:
    result = DecisionGuideExtractor().extract(
        _context("当任务复杂时，选择分步骤处理。", heading=["如何选择"])
    )
    assert result and result[0].atom_type is KnowledgeType.DECISION_GUIDE


def test_procedure_from_ordered_list() -> None:
    block = {
        "id": "list",
        "document_id": "doc1",
        "compile_run_id": "run1",
        "snapshot_id": "snap1",
        "file_path": "book/ch1.md",
        "block_type": "LIST",
        "ordinal": 1,
        "heading_path": ["步骤"],
        "logical_block_id": "L1",
        "content_hash": "h1",
        "raw_content": "1. 读取上下文\n2. 过滤噪声",
        "meta": {},
    }
    index = BlockIndex.build([block], [])
    context = ContextAssembler().assemble(block, index)
    result = ProcedureExtractor().extract(context)
    assert result and result[0].atom_type is KnowledgeType.PROCEDURE
    assert result[0].recommended_actions == ["读取上下文", "过滤噪声"]


def test_checklist_from_task_list() -> None:
    block = {
        "id": "list",
        "document_id": "doc1",
        "compile_run_id": "run1",
        "snapshot_id": "snap1",
        "file_path": "book/ch1.md",
        "block_type": "LIST",
        "ordinal": 1,
        "heading_path": ["清单"],
        "logical_block_id": "L1",
        "content_hash": "h1",
        "raw_content": "- [ ] 检查工具描述\n- [x] 检查权限",
        "meta": {},
    }
    index = BlockIndex.build([block], [])
    context = ContextAssembler().assemble(block, index)
    result = ChecklistExtractor().extract(context)
    assert result and result[0].atom_type is KnowledgeType.CHECKLIST
    assert result[0].recommended_actions == ["检查工具描述", "检查权限"]


def test_metric_and_constraint() -> None:
    metric = MetricExtractor().extract(
        _context("指标：任务成功率（公式：成功数/总数）。", block_type="METRIC_DECLARATION")
    )
    constraint = ConstraintExtractor().extract(_context("不得无限拼接历史；必须限制窗口大小。"))
    assert metric and metric[0].atom_type is KnowledgeType.METRIC
    assert metric[0].meta.get("formula") == "成功数/总数"
    assert constraint and constraint[0].atom_type is KnowledgeType.CONSTRAINT
    assert any(c.prohibited_actions for c in constraint)


def test_failure_mode_pair() -> None:
    result = FailureModeExtractor().extract(
        _context("失败原因：上下文溢出。解决：实施截断策略。", heading=["错误处理"])
    )
    assert result and result[0].atom_type is KnowledgeType.FAILURE_MODE
    assert result[0].recommended_actions


def test_experiment_claim() -> None:
    result = ExperimentClaimExtractor().extract(
        _context(
            "实验目的：验证上下文压缩的有效性。验收门禁：成功率不低于 90%。",
            heading=["实验 4-1"],
            block_type="EXPERIMENT_DECLARATION",
        )
    )
    assert result and result[0].atom_type is KnowledgeType.EXPERIMENT_CLAIM
    assert result[0].meta.get("experiment_id") == "4-1"


def test_evidence_claim_and_open_question() -> None:
    evidence = EvidenceClaimExtractor().extract(
        _context("实验表明，上下文压缩可降低 30% 的 Token 消耗。")
    )
    question = OpenQuestionExtractor().extract(_context("多模态上下文的统一表示仍待研究。"))
    assert evidence and evidence[0].atom_type is KnowledgeType.EVIDENCE_CLAIM
    assert question and question[0].atom_type is KnowledgeType.OPEN_QUESTION


def test_no_candidate_for_irrelevant_text() -> None:
    assert ConceptExtractor().extract(_context("这是一段普通文字。")) == []
    assert MetricExtractor().extract(_context("普通段落。")) == []


def test_candidates_have_sources_and_versions() -> None:
    result = ConceptExtractor().extract(_context("**术语**是指一个定义。"))
    assert result
    assert result[0].source_blocks
    assert result[0].source_blocks[0].source_block_id == "block1"
    assert result[0].extractor_version
    assert result[0].generation_method.value == "DETERMINISTIC"
