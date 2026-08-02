"""Cross-platform determinism: line endings, BOM, paths."""

from __future__ import annotations

from datetime import datetime

from aes_book.compiler.blocks import BlockBuilder
from aes_book.compiler.normalize import normalize_text
from aes_book.compiler.parser import MarkdownParser
from aes_book.model import SnapshotMetadata, SnapshotStatus


def _compile(text: str) -> list:
    commit = "a" * 40
    snapshot = SnapshotMetadata(
        snapshot_id=f"x:{commit}",
        source_id="x",
        repository_url="u",
        branch="main",
        commit_sha=commit,
        sync_time=datetime.now(),
        canonical_language="zh-CN",
        canonical_path="book/",
        license_id=None,
        license_review_required=False,
        file_count=0,
        chapter_count=0,
        experiment_count=0,
        external_repository_count=0,
        content_hash="0" * 64,
        manifest_hash="0" * 64,
        status=SnapshotStatus.READY,
        status_file_path=None,
        status_file_hash=None,
        parser_version="0.1.0",
        meta={},
        created_at=datetime.now(),
    )
    normalized = normalize_text(text).normalized
    tree = MarkdownParser().parse(normalized)
    builder = BlockBuilder(snapshot, "book/a.md", normalized, normalized.split("\n"))
    return builder.build(tree, "doc:1").blocks


def test_crlf_and_lf_produce_identical_blocks() -> None:
    lf = _compile("# 标题\n\n段落\n")
    crlf = _compile("# 标题\r\n\r\n段落\r\n")
    assert [b.content_hash for b in lf] == [b.content_hash for b in crlf]
    assert [b.normalized_content for b in lf] == [b.normalized_content for b in crlf]


def test_bom_does_not_change_hashes() -> None:
    no_bom = _compile("# 标题\n")
    with_bom = _compile("\ufeff# 标题\n")
    assert [b.content_hash for b in no_bom] == [b.content_hash for b in with_bom]


def test_forward_slash_paths_in_ids() -> None:
    blocks = _compile("# x\n")
    assert "\\" not in blocks[0].snapshot_block_id
    assert "/" in blocks[0].snapshot_block_id
