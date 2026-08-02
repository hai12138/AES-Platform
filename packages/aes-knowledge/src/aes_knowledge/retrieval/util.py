"""Deterministic helpers for the retrieval subsystem."""

from __future__ import annotations

import hashlib
import unicodedata


def stable_hash(*parts: str, length: int = 12) -> str:
    """Deterministic process/platform-independent hash (sha256 hex)."""
    payload = "\x1f".join(parts)
    digest = hashlib.sha256(payload.encode("utf-8")).hexdigest()
    return digest[:length]


def stable_id(prefix: str, *parts: str, length: int = 12) -> str:
    """Stable public id like ``prefix-hex``."""
    return f"{prefix}-{stable_hash(*parts, length=length)}"


def normalize_text(value: str) -> str:
    """NFC normalization + strip; never lowercases for content hashing."""
    return unicodedata.normalize("NFC", value).lstrip("\ufeff").strip()


def semantic_normalize(value: str) -> str:
    """NFC + casefold + whitespace collapse for comparison/hashing."""
    text = unicodedata.normalize("NFC", value).lstrip("\ufeff").casefold()
    return " ".join(text.split())
