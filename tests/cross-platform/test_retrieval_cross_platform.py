"""S7 cross-platform behavior: newlines, BOM, paths, determinism."""

from __future__ import annotations

from pathlib import Path

from aes_knowledge.retrieval.embedding import DeterministicEmbeddingProvider
from aes_knowledge.retrieval.tokenizer import fts_text
from tests.fixtures.retrieval_helpers import build_retrieval_harness


def test_crlf_and_lf_norm_same_embedding() -> None:
    provider = DeterministicEmbeddingProvider()
    crlf = provider.embed_query("外部工具调用必须设置超时。\r\n下一行")
    lf = provider.embed_query("外部工具调用必须设置超时。\n下一行")
    assert crlf == lf


def test_utf8_bom_handled_by_tokenizer() -> None:
    assert fts_text("\ufeff上下文窗口") == fts_text("上下文窗口")


def test_fts_text_consistent_across_platform_style_paths() -> None:
    posix = fts_text("book/chapter2.md")
    assert "book" in posix and "chapter2.md" in posix


def test_build_deterministic_across_reruns(tmp_path: Path) -> None:
    harness = build_retrieval_harness(tmp_path / "a")
    first = harness["indexer"].build(harness["projectors"])
    second = harness["indexer"].build(harness["projectors"])
    assert first["snapshot_id"] == second["snapshot_id"]
    harness["handle"].close()

    harness2 = build_retrieval_harness(tmp_path / "b")
    third = harness2["indexer"].build(harness2["projectors"])
    # Structure is deterministic even across separately-built fixture repos.
    assert first["document_type_counts"] == third["document_type_counts"]
    harness2["handle"].close()


def test_document_ids_platform_independent() -> None:
    from aes_knowledge.retrieval.model.enums import AuthorityLevel, DocumentType
    from aes_knowledge.retrieval.projection import build_projection

    doc = build_projection(
        document_type=DocumentType.SOURCE_BLOCK,
        entity_id="blk:1",
        entity_version="1",
        title="t",
        body="b",
        authority_level=AuthorityLevel.L0_SOURCE_BLOCK,
    )
    assert doc.document_id == "doc:SOURCE_BLOCK:blk:1:1"
    assert "/" not in doc.document_id and "\\" not in doc.document_id
