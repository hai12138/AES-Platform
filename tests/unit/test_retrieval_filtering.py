"""S7 authority/status filtering."""

from __future__ import annotations

from aes_knowledge.retrieval.filtering import (
    build_filter_spec,
    filter_documents,
)


def _doc(document_id: str, doc_type: str, status: str, authority: str) -> dict:
    return {
        "document_id": document_id,
        "document_type": doc_type,
        "status": status,
        "authority_level": authority,
        "source_snapshot": "",
        "evidence_level": "",
        "language": "",
        "meta": {},
    }


def test_rejected_and_removed_never_returned_by_default() -> None:
    docs = [
        _doc("r1", "STANDARD_RULE", "STABLE", "L7"),
        _doc("r2", "STANDARD_RULE", "REJECTED", "L7"),
        _doc("r3", "STANDARD_RULE", "REMOVED", "L7"),
    ]
    result = filter_documents(docs, build_filter_spec())
    assert [doc["document_id"] for doc in result] == ["r1"]


def test_review_required_hidden_without_candidates() -> None:
    docs = [
        _doc("a1", "KNOWLEDGE_ATOM", "ACCEPTED", "L2"),
        _doc("a2", "KNOWLEDGE_ATOM", "REVIEW_REQUIRED", "L1"),
    ]
    default = filter_documents(docs, build_filter_spec())
    assert [doc["document_id"] for doc in default] == ["a1"]
    research = filter_documents(
        docs, build_filter_spec(include_candidates=True)
    )
    assert {doc["document_id"] for doc in research} == {"a1", "a2"}


def test_authority_bounds() -> None:
    docs = [_doc("x", "KNOWLEDGE_ATOM", "ACCEPTED", "L2")]
    assert filter_documents(docs, build_filter_spec(min_authority=3)) == []
    assert len(filter_documents(docs, build_filter_spec(max_authority=2))) == 1


def test_type_and_status_filters() -> None:
    docs = [
        _doc("r", "STANDARD_RULE", "STABLE", "L7"),
        _doc("s", "SOURCE_BLOCK", "COMPILED", "L0"),
    ]
    only_rules = filter_documents(docs, build_filter_spec(document_types=["STANDARD_RULE"]))
    assert [doc["document_id"] for doc in only_rules] == ["r"]
    only_stable = filter_documents(docs, build_filter_spec(statuses=["STABLE"]))
    assert [doc["document_id"] for doc in only_stable] == ["r"]


def test_deprecated_requires_flag() -> None:
    docs = [_doc("d", "STANDARD_RULE", "DEPRECATED", "L6")]
    assert filter_documents(docs, build_filter_spec()) == []
    assert len(filter_documents(docs, build_filter_spec(include_deprecated=True))) == 1
