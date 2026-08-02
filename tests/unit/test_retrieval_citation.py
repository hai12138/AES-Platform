"""S7 citation building and validation."""

from __future__ import annotations

from aes_knowledge.retrieval.citation import CitationBuilder


def _block(block_id: str, raw: str) -> dict:
    return {
        "file_path": "book/chapter.md",
        "start_line": 1,
        "end_line": 2,
        "raw_content": raw,
        "content_hash": "h-" + block_id,
    }


def test_citation_valid_when_source_exists() -> None:
    blocks = {"blk:1": _block("blk:1", "外部工具调用必须设置超时。")}
    builder = CitationBuilder(lambda block_id: blocks.get(block_id))
    citation = builder.build(
        {
            "document_id": "doc:STANDARD_RULE:AES-500-001:1.0.0",
            "entity_id": "AES-500-001",
            "entity_version": "1.0.0",
            "document_type": "STANDARD_RULE",
            "source_snapshot": "snap-1",
            "source_blocks": ["blk:1"],
            "content_hash": "c",
            "citation_text": "外部工具调用必须设置超时。",
            "meta": {"rule_id": "AES-500-001", "file_path": "book/chapter.md"},
        },
        index_snapshot_id="SNAP-X",
    )
    assert citation.valid is True
    assert citation.validation_reason == "ok"
    assert citation.source_locations[0]["start_line"] == 1


def test_citation_invalid_when_source_missing() -> None:
    builder = CitationBuilder(lambda _block_id: None)
    citation = builder.build(
        {
            "document_id": "doc:KNOWLEDGE_ATOM:KA-1:1",
            "entity_id": "KA-1",
            "entity_version": "1",
            "document_type": "KNOWLEDGE_ATOM",
            "source_snapshot": "snap-1",
            "source_blocks": ["blk:missing"],
            "content_hash": "c",
            "citation_text": "内容",
            "meta": {},
        },
        index_snapshot_id="SNAP-X",
    )
    assert citation.valid is False
    assert "missing" in citation.validation_reason


def test_governance_entity_citation() -> None:
    builder = CitationBuilder(lambda _block_id: None)
    citation = builder.build(
        {
            "document_id": "doc:PROFILE:coding-agent:1.0.0",
            "entity_id": "coding-agent",
            "entity_version": "1.0.0",
            "document_type": "PROFILE",
            "source_snapshot": "",
            "source_blocks": [],
            "content_hash": "c",
            "citation_text": "编码 Agent 画像",
            "meta": {"profile_id": "coding-agent"},
        },
        index_snapshot_id="SNAP-X",
    )
    assert citation.valid is True
    assert "governance" in citation.validation_reason
