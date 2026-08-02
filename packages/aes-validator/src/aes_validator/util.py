"""Deterministic helpers for the validator."""

from __future__ import annotations

import hashlib
import re
import unicodedata


SECRET_PATTERNS = [
    (r"(?i)\b(sk|pk|api[_-]?key|secret|token|password)\s*[=:]\s*['\"][A-Za-z0-9_\-]{12,}['\"]", "inline-secret"),
    (r"(?i)AKIA[0-9A-Z]{16}", "aws-access-key"),
    (r"ghp_[A-Za-z0-9]{36}", "github-token"),
]


def stable_hash(*parts: str, length: int = 12) -> str:
    return hashlib.sha256("\x1f".join(parts).encode("utf-8")).hexdigest()[:length]


def redact(value: str) -> str:
    return re.sub(r"[A-Za-z0-9_\-\.]{8,}", "***", value)


def find_secrets(text: str, limit: int = 5) -> list[tuple[int, str, str]]:
    """Return [(line_no, kind, redacted_excerpt)] without leaking values."""
    hits: list[tuple[int, str, str]] = []
    for line_no, line in enumerate(text.splitlines(), start=1):
        for pattern, kind in SECRET_PATTERNS:
            if re.search(pattern, line):
                hits.append((line_no, kind, redact(line.strip()[:120])))
                break
        if len(hits) >= limit:
            break
    return hits


def normalize_text(value: str) -> str:
    return unicodedata.normalize("NFC", value).lstrip("\ufeff").strip()
