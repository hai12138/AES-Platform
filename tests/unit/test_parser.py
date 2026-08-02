"""Markdown AST parser feature coverage (markdown-it-py based)."""

from __future__ import annotations

from aes_book.compiler.parser import MarkdownParser, PARSER_VERSION


def _types(text: str) -> list[str]:
    tree = MarkdownParser().parse(text)
    types = [token.type for token in tree.tokens]
    for token in tree.tokens:
        if token.children:
            types.extend(child.type for child in token.children)
    return types


def test_parser_version_is_stable() -> None:
    assert "markdown-it-py" in PARSER_VERSION


def test_atx_and_setext_headings() -> None:
    types = _types("# H1\n\nH2\n===\n\nH3\n---\n")
    assert types.count("heading_open") == 3


def test_paragraph_and_thematic_break() -> None:
    types = _types("para one\n\npara two\n\n---\n")
    assert types.count("paragraph_open") == 2
    assert "hr" in types


def test_ordered_unordered_nested_and_task_lists() -> None:
    text = "- a\n- b\n  1. nested\n\n1. one\n2. two\n\n- [x] done\n- [ ] todo\n"
    types = _types(text)
    assert "bullet_list_open" in types
    assert "ordered_list_open" in types
    assert types.count("list_item_open") >= 4


def test_quote_blocks() -> None:
    assert "blockquote_open" in _types("> quoted\n> line\n")


def test_fenced_and_indented_code_with_language() -> None:
    parser = MarkdownParser()
    tokens = parser.parse("```python\nprint(1)\n```\n\n    indented code\n").tokens
    fences = [token for token in tokens if token.type == "fence"]
    assert len(fences) == 1
    assert fences[0].info == "python"
    assert "code_block" in [token.type for token in tokens]


def test_gfm_table() -> None:
    text = "| a | b |\n| :-- | --: |\n| 1 | 2 |\n"
    types = _types(text)
    assert "table_open" in types
    assert "tr_open" in types
    assert "th_open" in types
    assert "td_open" in types


def test_inline_markup() -> None:
    types = _types("`code` and *em* and **strong** and ~~del~~\n")
    assert "code_inline" in types
    assert "em_open" in types
    assert "strong_open" in types


def test_links_and_images() -> None:
    text = "[text](https://example.com) and ![alt](img.png) and [ref][1]\n\n[1]: /target\n"
    types = _types(text)
    assert "link_open" in types
    assert "image" in types


def test_html_block_is_parsed_not_rendered() -> None:
    types = _types("<div>\n<script>alert(1)</script>\n</div>\n")
    assert "html_block" in types


def test_footnotes() -> None:
    types = _types("text[^1]\n\n[^1]: note content\n")
    assert "footnote_open" in types or "footnote_block_open" in types


def test_escapes() -> None:
    types = _types("\\*not emphasis\\* and \\# not heading\n")
    assert "text" in types
    assert "heading_open" not in types


def test_front_matter() -> None:
    types = _types("---\ntitle: test\n---\n\nbody\n")
    assert "front_matter" in types


def test_math_block() -> None:
    types = _types("$$\nE=mc^2\n$$\n")
    assert "math_block" in types or "math_block_open" in types


def test_empty_paragraphs_and_whitespace_are_preserved() -> None:
    types = _types("a\n\n\n\nb\n")
    assert types.count("paragraph_open") == 2


def test_cjk_mixed_content() -> None:
    types = _types("## 第 1 章\n\n上下文窗口是 Agent 决策的关键约束。\n")
    assert types.count("heading_open") == 1
