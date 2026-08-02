"""Stable Source Block ID algorithms (S3)."""

from __future__ import annotations

import hashlib


def heading_hash(heading_path: list[str]) -> str:
    """First 6 hex chars of sha256 over the joined heading path."""
    payload = "\n".join(heading_path).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()[:6]


def snapshot_block_id(
    commit_sha: str,
    file_path: str,
    heading_path: list[str],
    ordinal: int,
) -> str:
    """Frozen AAB format: AAB:<commit40>:<file>:<heading-hash>:<ordinal>."""
    return (
        f"AAB:{commit_sha}:{file_path}:{heading_hash(heading_path)}:{ordinal}"
    )


def logical_block_id(
    file_path: str,
    heading_path: list[str],
    block_type: str,
    normalized_content: str,
    occurrence: int,
) -> str:
    """ADR-0002 logical id: AABL:<file>:<heading-hash>:<norm-hash32>:<occurrence>."""
    payload = f"{block_type}\x00{normalized_content}".encode("utf-8")
    norm_hash = hashlib.sha256(payload).hexdigest()[:32]
    return f"AABL:{file_path}:{heading_hash(heading_path)}:{norm_hash}:{occurrence}"
