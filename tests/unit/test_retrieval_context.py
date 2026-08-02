"""S7 context assembly ordering and budgets."""

from __future__ import annotations

from aes_knowledge.retrieval.context import ContextAssembler, estimate_tokens
from aes_knowledge.retrieval.model.enums import AuthorityLevel, DocumentType
from aes_knowledge.retrieval.model.types import SearchResult


def _result(
    document_id: str,
    doc_type: DocumentType,
    authority: AuthorityLevel,
    title: str,
) -> SearchResult:
    return SearchResult(
        rank=1,
        document_id=document_id,
        document_type=doc_type,
        entity_id=document_id,
        entity_version="1",
        title=title,
        status="STABLE",
        authority_level=authority,
        excerpt="内容",
    )


def test_section_order_rules_before_raw_source() -> None:
    raw = _result("raw", DocumentType.SOURCE_BLOCK, AuthorityLevel.L0_SOURCE_BLOCK, "原始")
    rule = _result("rule", DocumentType.STANDARD_RULE, AuthorityLevel.L7_RULE_STABLE, "规则")
    atom = _result("atom", DocumentType.KNOWLEDGE_ATOM, AuthorityLevel.L2_ATOM_ACCEPTED, "知识")
    package = ContextAssembler().assemble(
        [raw, atom, rule],
        task="test",
        budget_tokens=10_000,
    )
    sections = [section["section"] for section in package.sections]
    assert sections == ["formal_rules", "accepted_knowledge", "raw_source"]


def test_budget_truncates_at_unit_boundary() -> None:
    rule = _result("rule", DocumentType.STANDARD_RULE, AuthorityLevel.L7_RULE_STABLE, "规则" * 100)
    package = ContextAssembler().assemble(
        [rule],
        task="test",
        budget_tokens=1,
    )
    assert package.used_tokens == 0
    assert package.sections == []


def test_dedup_same_document_once() -> None:
    doc = _result("d1", DocumentType.KNOWLEDGE_ATOM, AuthorityLevel.L2_ATOM_ACCEPTED, "标题")
    package = ContextAssembler().assemble(
        [doc, doc],
        task="test",
        budget_tokens=10_000,
    )
    assert len(package.results) == 1


def test_include_raw_false_drops_source_section() -> None:
    raw = _result("raw", DocumentType.SOURCE_BLOCK, AuthorityLevel.L0_SOURCE_BLOCK, "原始")
    package = ContextAssembler().assemble(
        [raw],
        task="test",
        budget_tokens=10_000,
        include_raw=False,
    )
    assert package.sections == []


def test_estimate_tokens_monotonic() -> None:
    assert estimate_tokens("长文本" * 10) > estimate_tokens("短")
