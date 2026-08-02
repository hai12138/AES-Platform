"""Text normalization policy: BOM, line endings, NFC."""

from __future__ import annotations

from aes_book.compiler.normalize import count_lines, normalize_text


def test_bom_is_stripped_and_recorded() -> None:
    result = normalize_text("\ufeff# Title\n")
    assert result.had_bom is True
    assert result.normalized == "# Title\n"


def test_crlf_and_cr_normalize_to_lf() -> None:
    crlf = normalize_text("a\r\nb\r\n")
    cr = normalize_text("a\rb\r")
    assert crlf.normalized == "a\nb\n"
    assert cr.normalized == "a\nb\n"
    assert crlf.line_ending == "\r\n"
    assert cr.line_ending == "\r"


def test_nfc_normalization() -> None:
    composed = "é"
    decomposed = "e\u0301"
    assert normalize_text(decomposed).normalized == composed
    assert normalize_text(decomposed).raw == decomposed


def test_raw_preserved() -> None:
    result = normalize_text("raw\r\nline")
    assert result.raw == "raw\r\nline"


def test_count_lines() -> None:
    assert count_lines("") == 1
    assert count_lines("a\nb") == 2
    assert count_lines("a\nb\n") == 3
