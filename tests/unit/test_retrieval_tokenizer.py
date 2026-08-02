"""S7 tokenizer: CJK segmentation, FTS safety, cross-platform stability."""

from __future__ import annotations

import unicodedata

from aes_knowledge.retrieval.tokenizer import (
    build_fts_match,
    cjk_segment,
    detect_language,
    fts_text,
    fts_query_tokens,
)


def test_cjk_segment_inserts_spaces_between_cjk() -> None:
    assert cjk_segment("混合检索") == "混 合 检 索"
    assert cjk_segment("混合retrieval检索") == "混 合retrieval检 索"
    assert cjk_segment("abc") == "abc"


def test_fts_text_normalizes_nfc() -> None:
    decomposed = unicodedata.normalize("NFD", "上下文窗口")
    assert fts_text(decomposed) == fts_text("上下文窗口")


def test_fts_query_tokens_safe_quoting_blocks_syntax_injection() -> None:
    tokens = fts_query_tokens('AES-500-001 OR "工具" NEAR(*)')
    for token in tokens:
        assert token.startswith('"') and token.endswith('"')
    assert " OR " not in " ".join(tokens)
    assert "NEAR" not in " ".join(tokens)
    assert "(" not in " ".join(tokens)


def test_fts_query_keeps_rule_ids_intact() -> None:
    tokens = fts_query_tokens("AES-500-001")
    assert tokens == ['"aes-500-001"']


def test_fts_query_drops_stop_words() -> None:
    tokens = fts_query_tokens("如何 追溯 工具 超时 规则 来源")
    joined = " ".join(tokens)
    assert "追溯" not in joined
    assert "规则" not in joined
    assert '"工"' in joined and '"超"' in joined


def test_fts_match_short_query_and_long_query() -> None:
    short = build_fts_match("工具 超时")
    assert short == '"工" AND "具" AND "超" AND "时"'
    long_expr = build_fts_match("外部工具调用必须设置超时")
    assert ' AND (' in long_expr
    assert long_expr.endswith(")")


def test_prefix_query_marks_last_token() -> None:
    expr = build_fts_match("工具 超时", prefix_last=True)
    assert expr.endswith('"时"*')


def test_empty_query_returns_empty_match() -> None:
    assert build_fts_match("") == ""
    assert fts_query_tokens("  ") == []


def test_detect_language_zh_en_mixed() -> None:
    assert detect_language("上下文窗口") == "zh"
    assert detect_language("agent loop") == "en"
    assert detect_language("Agent 循环") == "mixed"
