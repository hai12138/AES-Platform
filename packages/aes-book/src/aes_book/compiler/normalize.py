"""Text normalization: BOM, line endings, Unicode NFC (fixed policy)."""

from __future__ import annotations

import unicodedata
from dataclasses import dataclass


@dataclass(frozen=True)
class NormalizedText:
    raw: str
    normalized: str
    had_bom: bool
    line_ending: str


def normalize_text(text: str) -> NormalizedText:
    """Normalize for hashing/comparison while preserving the raw text.

    Fixed policy:
    * UTF-8 BOM at the start is stripped and recorded (never hashed);
    * CRLF and CR are normalized to LF for the normalized form only;
    * Unicode NFC is applied to the normalized form only;
    * the raw form is kept byte-faithful (minus the leading BOM marker).
    """
    had_bom = text.startswith("\ufeff")
    if had_bom:
        text = text[1:]
    line_ending = "\r\n" if "\r\n" in text else "\r" if "\r" in text else "\n"
    raw = text
    normalized = unicodedata.normalize("NFC", text).replace("\r\n", "\n").replace("\r", "\n")
    return NormalizedText(raw=raw, normalized=normalized, had_bom=had_bom, line_ending=line_ending)


def count_lines(text: str) -> int:
    if not text:
        return 1
    return text.count("\n") + 1
