"""Deterministic helpers for workflows."""

from __future__ import annotations

import hashlib
import unicodedata


def stable_hash(*parts: str, length: int = 12) -> str:
    return hashlib.sha256("\x1f".join(parts).encode("utf-8")).hexdigest()[:length]


def normalize_text(value: str) -> str:
    return unicodedata.normalize("NFC", value).lstrip("\ufeff").strip()
