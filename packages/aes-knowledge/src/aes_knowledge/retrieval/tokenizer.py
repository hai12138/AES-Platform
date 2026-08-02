"""Deterministic cross-platform text preprocessing for FTS5.

Chinese strategy (tokenizer_version ``cjk-char-v1``): consecutive CJK characters
are separated with spaces before indexing/queries, so SQLite's built-in
``unicode61`` tokenizer indexes each CJK character as a token.  This avoids any
external segmentation dependency, behaves identically on Windows/Linux/macOS
and lets exact terms and rule ids be retrieved precisely.  English text is
kept as word tokens; mixed text is handled by the same pass.
"""

from __future__ import annotations

import re
import unicodedata

from aes_knowledge.retrieval.version import TOKENIZER_VERSION


_CJK_RE = re.compile(
    "[\u3040-\u30ff\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff\U00020000-\U0002ebef]"
)

# CJK function characters and query-intent words are not content terms; they
# are dropped so long natural-language queries do not over-constrain FTS.
CJK_STOP_CHARS = set(
    "的了与和是在为于及而则之其此这那或有又以也把被对从向并"
)
QUERY_STOP_WORDS = {
    "how", "what", "why", "when", "where", "which", "please", "give", "show",
    "a", "an", "the", "must", "should", "shall", "will", "would", "can", "do",
    "如何", "怎么", "什么", "为什么", "请", "提供", "完整", "追溯", "来源",
    "章节", "候选", "规则", "建议", "对比", "比较", "区别", "与", "的",
}


def _strip_stop_words(text: str) -> str:
    """Remove intent/function words from the raw query before segmentation."""
    lowered = text.lower()
    for word in sorted(QUERY_STOP_WORDS, key=len, reverse=True):
        if word.isascii():
            lowered = re.sub(rf"\b{re.escape(word)}\b", " ", lowered)
        else:
            lowered = lowered.replace(word, " ")
    return lowered


def is_cjk(char: str) -> bool:
    return _CJK_RE.match(char) is not None


def cjk_segment(value: str) -> str:
    """Insert a space between consecutive CJK characters."""
    out: list[str] = []
    for char in value:
        if out and is_cjk(out[-1]) and is_cjk(char):
            out.append(" ")
        out.append(char)
    return "".join(out)


def fts_text(value: str) -> str:
    """Normalize + CJK-segment text before storing into FTS columns."""
    text = unicodedata.normalize("NFC", (value or "").lstrip("\ufeff")).strip()
    return cjk_segment(text)


def fts_query_tokens(query: str) -> list[str]:
    """Split a raw query into safe, quoted FTS5 phrase tokens."""
    text = _strip_stop_words(query or "")
    text = unicodedata.normalize("NFC", text).strip()
    if not text:
        return []
    segmented = cjk_segment(text)
    # Split on any non-alphanumeric (keep CJK already spaced; ASCII identifiers
    # like AES-TOOL-001 keep their hyphens and become one token).
    tokens = re.findall(r"[^\W_]+(?:[-\w]*[^\W_]+)*", segmented, flags=re.UNICODE)
    safe: list[str] = []
    for token in tokens:
        bare = token.strip('"')
        if len(bare) == 1 and bare in CJK_STOP_CHARS:
            continue
        if bare.lower() in QUERY_STOP_WORDS:
            continue
        if len(token) > 128:
            token = token[:128]
        safe.append('"' + token.replace('"', '""') + '"')
    return safe


def build_fts_match(query: str, *, prefix_last: bool = False) -> str:
    """Build an FTS5 MATCH expression with AND semantics and safe quoting."""
    tokens = fts_query_tokens(query)
    if not tokens:
        return ""
    if prefix_last:
        last = tokens[-1]
        # ``"abc"*`` yields a prefix query on the last phrase token.
        tokens[-1] = last + "*"
    if len(tokens) <= 4:
        return " AND ".join(tokens)
    # Long Chinese/natural queries: AND over the first two tokens, OR over the
    # remainder.  Keeps precision for the core terms and adds recall for
    # verbose queries without relaxing quoting safety.
    return " AND ".join(tokens[:2]) + " AND (" + " OR ".join(tokens[2:]) + ")"


def detect_language(text: str) -> str:
    """Heuristic language tag for projections (zh/en/mixed/unknown)."""
    cjk_count = sum(1 for char in text if is_cjk(char))
    ascii_count = sum(1 for char in text if char.isascii() and char.isalpha())
    if cjk_count and ascii_count:
        return "mixed"
    if cjk_count:
        return "zh"
    if ascii_count:
        return "en"
    return "unknown"


__all__ = [
    "TOKENIZER_VERSION",
    "is_cjk",
    "cjk_segment",
    "fts_text",
    "fts_query_tokens",
    "build_fts_match",
    "detect_language",
]
