"""Deterministic helpers for S9."""

from __future__ import annotations

import hashlib
from pathlib import Path


def stable_hash(*parts: str, length: int = 12) -> str:
    return hashlib.sha256("\x1f".join(parts).encode("utf-8")).hexdigest()[:length]


def project_fingerprint(root: Path) -> str:
    """Stable content fingerprint over relative paths + file hashes."""
    entries: list[tuple[str, str]] = []
    for path in sorted(root.rglob("*")):
        if not path.is_file():
            continue
        rel = path.relative_to(root).as_posix()
        if rel.startswith((".git/", ".venv/", "node_modules/", "__pycache__/")):
            continue
        try:
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
        except OSError:
            continue
        entries.append((rel, digest))
    return stable_hash(
        *(f"{rel}\x1e{digest}" for rel, digest in entries), length=64
    )


def redact(value: str, limit: int = 200) -> str:
    import re

    value = re.sub(r"(?i)(api[_-]?key|secret|token|password)\s*[=:]\s*\S+", r"\1=***", value)
    return value[:limit]
