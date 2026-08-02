"""Deterministic helpers for the inspector."""

from __future__ import annotations

import hashlib
import unicodedata


def stable_hash(*parts: str, length: int = 12) -> str:
    payload = "\x1f".join(parts)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:length]


def normalize_text(value: str) -> str:
    return unicodedata.normalize("NFC", value).lstrip("\ufeff").strip()
