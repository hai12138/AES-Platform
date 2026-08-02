"""Stable ID algorithms: determinism, patterns, duplicate disambiguation."""

from __future__ import annotations

import re

from aes_book.compiler.ids import heading_hash, logical_block_id, snapshot_block_id

SNAPSHOT_ID_RE = re.compile(r"^AAB:[a-f0-9]{40}:.+:.+:[0-9]+$")
LOGICAL_ID_RE = re.compile(r"^AABL:.+:.+:[a-f0-9]{32}:[0-9]+$")


def test_snapshot_block_id_matches_frozen_pattern() -> None:
    block_id = snapshot_block_id(
        "0123456789abcdef0123456789abcdef01234567",
        "book/ch-01.md",
        ["第 1 章", "1.3 上下文窗口"],
        12,
    )
    assert SNAPSHOT_ID_RE.match(block_id)
    assert block_id == (
        "AAB:0123456789abcdef0123456789abcdef01234567:"
        "book/ch-01.md:"
        f"{heading_hash(['第 1 章', '1.3 上下文窗口'])}:12"
    )


def test_snapshot_block_id_is_deterministic_and_order_free() -> None:
    args = (
        "a" * 40,
        "book/ch-01.md",
        ["第 1 章"],
        3,
    )
    assert snapshot_block_id(*args) == snapshot_block_id(*args)


def test_snapshot_block_id_distinguishes_same_heading_duplicates() -> None:
    heading = ["重复标题"]
    first = snapshot_block_id("b" * 40, "book/x.md", heading, 5)
    second = snapshot_block_id("b" * 40, "book/x.md", heading, 6)
    assert first != second


def test_logical_block_id_matches_adr_pattern() -> None:
    logical = logical_block_id(
        "book/ch-01.md",
        ["第 1 章"],
        "PARAGRAPH",
        "上下文窗口是 Agent 决策的关键约束。",
        0,
    )
    assert LOGICAL_ID_RE.match(logical)


def test_logical_block_id_ignores_snapshot_and_is_content_addressed() -> None:
    first = logical_block_id("book/a.md", ["章"], "PARAGRAPH", "内容 A", 0)
    second = logical_block_id("book/a.md", ["章"], "PARAGRAPH", "内容 A", 0)
    different = logical_block_id("book/a.md", ["章"], "PARAGRAPH", "内容 B", 0)
    assert first == second
    assert first != different


def test_logical_block_id_occurrence_distinguishes_repeated_content() -> None:
    first = logical_block_id("book/a.md", ["章"], "PARAGRAPH", "相同内容", 0)
    second = logical_block_id("book/a.md", ["章"], "PARAGRAPH", "相同内容", 1)
    assert first != second


def test_heading_hash_is_six_hex_chars() -> None:
    assert len(heading_hash(["第 1 章"])) == 6
    assert heading_hash([]) == heading_hash([])
