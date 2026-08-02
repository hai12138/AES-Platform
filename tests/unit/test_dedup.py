"""Deduplication: exact, normalized, near, conflict, supplementary."""

from __future__ import annotations

from aes_knowledge.dedup import DedupKind, dedup_candidate
from aes_knowledge.model import AtomCandidate, KnowledgeAtom, KnowledgeType, ReviewStatus


def _atom(statement: str, title: str = "T", atom_type: KnowledgeType = KnowledgeType.PRINCIPLE):
    return KnowledgeAtom(
        knowledge_id=f"KA-x-{statement[:4]}",
        atom_type=atom_type,
        title=title,
        statement=statement,
        review_status=ReviewStatus.ACCEPTED,
    )


def _candidate(statement: str, title: str = "T", atom_type: KnowledgeType = KnowledgeType.PRINCIPLE):
    return AtomCandidate(
        atom_type=atom_type,
        title=title,
        statement=statement,
        extractor_id="t",
        extractor_version="1",
    )


def test_exact_duplicate() -> None:
    candidate = _candidate("内容相同")
    existing = _atom("内容相同")
    result = dedup_candidate(candidate, [existing])
    assert result.kind is DedupKind.EXACT


def test_normalized_duplicate() -> None:
    existing = _atom("内容 相同")
    result = dedup_candidate(_candidate("内容相同"), [existing])
    assert result.kind is DedupKind.NORMALIZED


def test_near_duplicate() -> None:
    existing = _atom("上下文窗口是稀缺资源，应优先引用。", title="上下文窗口")
    result = dedup_candidate(
        _candidate("上下文窗口是稀缺资源，应优先引用！", title="上下文窗口"), [existing]
    )
    assert result.kind is DedupKind.NEAR


def test_conflict() -> None:
    existing = _atom("应该使用大窗口", title="窗口大小")
    result = dedup_candidate(_candidate("禁止使用小窗口", title="窗口大小"), [existing])
    assert result.kind is DedupKind.CONFLICT


def test_supplementary_when_unrelated() -> None:
    existing = _atom("关于记忆的知识")
    result = dedup_candidate(_candidate("关于工具调用的知识"), [existing])
    assert result.kind is DedupKind.SUPPLEMENTARY
