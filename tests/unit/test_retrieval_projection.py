"""S7 projection determinism and eligibility."""

from __future__ import annotations

from aes_knowledge.retrieval.model.enums import AuthorityLevel, DocumentType
from aes_knowledge.retrieval.projection import (
    build_projection,
    projection_content_hash,
)


def test_projection_id_format() -> None:
    doc = build_projection(
        document_type=DocumentType.STANDARD_RULE,
        entity_id="AES-500-001",
        entity_version="1.0.0",
        title="外部工具必须定义超时",
        body="外部工具调用必须设置超时。",
        authority_level=AuthorityLevel.L7_RULE_STABLE,
    )
    assert doc.document_id == "doc:STANDARD_RULE:AES-500-001:1.0.0"
    assert doc.projection_version == "p1"
    assert len(doc.content_hash) == 64


def test_projection_hash_is_deterministic_and_content_sensitive() -> None:
    kwargs = dict(
        document_type=DocumentType.KNOWLEDGE_ATOM,
        entity_id="KA-1",
        entity_version="1",
        title="标题",
        body="正文",
        authority_level=AuthorityLevel.L2_ATOM_ACCEPTED,
    )
    first = build_projection(**kwargs)
    second = build_projection(**kwargs)
    assert first.content_hash == second.content_hash
    changed = build_projection(**{**kwargs, "body": "正文已修改"})
    assert first.content_hash != changed.content_hash


def test_status_change_changes_projection_hash() -> None:
    kwargs = dict(
        document_type=DocumentType.KNOWLEDGE_ATOM,
        entity_id="KA-2",
        entity_version="1",
        title="标题",
        body="正文",
        status="REVIEW_REQUIRED",
        authority_level=AuthorityLevel.L1_ATOM_CANDIDATE,
    )
    accepted = build_projection(**{**kwargs, "status": "ACCEPTED",
                                   "authority_level": AuthorityLevel.L2_ATOM_ACCEPTED})
    candidate = build_projection(**kwargs)
    assert accepted.content_hash != candidate.content_hash


def test_projection_content_hash_stable_across_dict_order() -> None:
    doc = build_projection(
        document_type=DocumentType.SOURCE_BLOCK,
        entity_id="blk:1",
        entity_version="1",
        title="t",
        body="b",
        source_blocks=["x", "y"],
        authority_level=AuthorityLevel.L0_SOURCE_BLOCK,
    )
    assert projection_content_hash(doc) == doc.content_hash
