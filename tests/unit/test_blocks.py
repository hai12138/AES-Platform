"""AST -> Source Block mapping: headings, code, tables, lists, quotes."""

from __future__ import annotations

from datetime import datetime

from aes_book.compiler.blocks import BlockBuilder
from aes_book.compiler.model import BlockType
from aes_book.compiler.normalize import normalize_text
from aes_book.compiler.parser import MarkdownParser
from aes_book.model import SnapshotMetadata, SnapshotStatus

COMMIT = "0123456789abcdef0123456789abcdef01234567"


def _snapshot() -> SnapshotMetadata:
    return SnapshotMetadata(
        snapshot_id=f"ai-agent-book:{COMMIT}",
        source_id="ai-agent-book",
        repository_url="https://github.com/bojieli/ai-agent-book",
        branch="main",
        commit_sha=COMMIT,
        sync_time=datetime.fromisoformat("2026-08-02T00:00:00"),
        canonical_language="zh-CN",
        canonical_path="book/",
        license_id="Apache-2.0",
        license_review_required=False,
        file_count=1,
        chapter_count=1,
        experiment_count=1,
        external_repository_count=0,
        content_hash="0" * 64,
        manifest_hash="1" * 64,
        status=SnapshotStatus.READY,
        status_file_path=None,
        status_file_hash=None,
        parser_version="0.1.0",
        meta={},
        created_at=datetime.fromisoformat("2026-08-02T00:00:00"),
    )


def compile_text(text: str, file_path: str = "book/ch-01.md", from_experiment: bool = False):
    normalized = normalize_text(text).normalized
    lines = normalized.split("\n")
    tree = MarkdownParser().parse(normalized)
    builder = BlockBuilder(
        _snapshot(), file_path, normalized, lines, from_experiment=from_experiment
    )
    return builder.build(tree, f"doc:{file_path}")


def _types(result) -> list[BlockType]:
    return [block.block_type for block in result.blocks]


def test_document_and_heading_hierarchy() -> None:
    result = compile_text("# 第 1 章\n\n正文\n\n## 1.1 节\n\n内容\n")
    types = _types(result)
    assert BlockType.DOCUMENT in types
    assert types.count(BlockType.HEADING) == 2
    heading_blocks = [b for b in result.blocks if b.block_type is BlockType.HEADING]
    assert heading_blocks[0].heading_path == ["第 1 章"]
    assert heading_blocks[1].heading_path == ["第 1 章", "1.1 节"]


def test_heading_level_jump_keeps_content() -> None:
    result = compile_text("# A\n\n## B\n\n### C\n\n#### D\n\n段落\n")
    heading_paths = [
        block.heading_path for block in result.blocks if block.block_type is BlockType.HEADING
    ]
    assert heading_paths == [["A"], ["A", "B"], ["A", "B", "C"], ["A", "B", "C", "D"]]
    assert any(block.block_type is BlockType.PARAGRAPH for block in result.blocks)


def test_duplicate_headings_are_kept_separate() -> None:
    result = compile_text("# 重复\n\na\n\n# 重复\n\nb\n")
    headings = [b for b in result.blocks if b.block_type is BlockType.HEADING]
    assert len(headings) == 2
    assert headings[0].heading_path == headings[1].heading_path == ["重复"]
    assert headings[0].snapshot_block_id != headings[1].snapshot_block_id


def test_document_without_heading() -> None:
    result = compile_text("只有正文，没有标题。\n")
    assert BlockType.DOCUMENT in _types(result)
    assert any(b.block_type is BlockType.PARAGRAPH for b in result.blocks)


def test_preamble_before_first_heading() -> None:
    result = compile_text("前导内容\n\n# 标题\n")
    paragraphs = [b for b in result.blocks if b.block_type is BlockType.PARAGRAPH]
    assert paragraphs[0].heading_path == []


def test_code_block_preserves_raw_language_fence() -> None:
    result = compile_text(
        "```python\nprint('hello')\n# 注释\n```\n\n    indented line\n",
        file_path="chapter1/context/README.md",
        from_experiment=True,
    )
    code_blocks = [b for b in result.blocks if b.block_type is BlockType.CODE_BLOCK]
    assert len(code_blocks) == 2
    fenced = code_blocks[0]
    assert fenced.language == "python"
    assert fenced.meta["fence"] == "```"
    assert "print('hello')" in fenced.raw_content
    assert fenced.meta["suspected_executable"] is True
    assert fenced.meta["from_experiment"] is True
    assert code_blocks[1].language == ""
    assert code_blocks[1].meta["fence"] == "indented"


def test_code_with_markdown_content_not_parsed_as_blocks() -> None:
    result = compile_text("```md\n# 这不是标题\n\n**不是粗体**\n```\n")
    assert not any(b.block_type is BlockType.HEADING for b in result.blocks)
    code = [b for b in result.blocks if b.block_type is BlockType.CODE_BLOCK]
    assert len(code) == 1
    assert "# 这不是标题" in code[0].raw_content


def test_table_preserves_rows_alignment_and_cells() -> None:
    result = compile_text("| 名称 | 值 |\n| :-- | --: |\n| a | 1 |\n| b | 2 |\n")
    tables = [b for b in result.blocks if b.block_type is BlockType.TABLE]
    assert len(tables) == 1
    table = tables[0]
    assert table.meta["rows"] == [["名称", "值"], ["a", "1"], ["b", "2"]]
    assert table.meta["align"] == ["left", "right"]
    assert sum(1 for b in result.blocks if b.block_type is BlockType.TABLE_ROW) == 3
    assert "| 名称 | 值 |" in table.raw_content


def test_nested_lists_and_quote_hierarchy() -> None:
    result = compile_text("- a\n  - b\n    - c\n\n> quote\n> > nested\n")
    lists = [b for b in result.blocks if b.block_type is BlockType.LIST]
    items = [b for b in result.blocks if b.block_type is BlockType.LIST_ITEM]
    assert len(lists) == 3
    assert len(items) == 3
    assert any(b.block_type is BlockType.QUOTE for b in result.blocks)


def test_parent_child_edges() -> None:
    result = compile_text("# 章\n\n段落内容\n\n```py\nx=1\n```\n")
    parent_edges = [e for e in result.edges if e.edge_type.value == "PARENT"]
    assert parent_edges
    next_edges = [e for e in result.edges if e.edge_type.value == "NEXT"]
    assert next_edges


def test_link_and_image_blocks_emitted() -> None:
    result = compile_text("看 [文档](doc.md) 和 ![图](img.png)\n")
    types = _types(result)
    assert BlockType.LINK in types
    assert BlockType.IMAGE_REFERENCE in types


def test_html_and_formula_blocks() -> None:
    result = compile_text("<div>html</div>\n\n$$\nx^2\n$$\n")
    types = _types(result)
    assert BlockType.HTML_BLOCK in types
    assert BlockType.FORMULA in types
