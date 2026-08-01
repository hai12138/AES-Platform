"""Source mirror filesystem layout (baseline 7.1) with path safety."""

from __future__ import annotations

import re
from pathlib import Path

from aes_book.errors import SourceUrlError
from aes_core.errors import ErrorCode
from aes_core.paths import resolve_within_root

SOURCE_ID_RE = re.compile(r"^[A-Za-z0-9_.-]+$")


def validate_source_id(source_id: str) -> None:
    if source_id in ("", ".", "..") or not SOURCE_ID_RE.match(source_id):
        raise SourceUrlError(
            ErrorCode.SOURCE_INVALID,
            f"invalid source_id {source_id!r} (allowed: [A-Za-z0-9_.-]+)",
        )


def source_root(sources_root: Path, source_id: str) -> Path:
    validate_source_id(source_id)
    return resolve_within_root(sources_root, source_id, must_exist=False)


def snapshots_dir(source_dir: Path) -> Path:
    return source_dir / "snapshots"


def snapshot_dir(source_dir: Path, commit_sha: str) -> Path:
    return snapshots_dir(source_dir) / commit_sha


def staging_dir(source_dir: Path, token: str) -> Path:
    return snapshots_dir(source_dir) / f".staging-{token}"


def mirrors_dir(source_dir: Path) -> Path:
    return source_dir / "mirrors"


def manifests_dir(source_dir: Path) -> Path:
    return source_dir / "manifests"


def licenses_dir(source_dir: Path) -> Path:
    return source_dir / "licenses"


def current_json_path(source_dir: Path) -> Path:
    return source_dir / "current.json"


def lock_path(sources_root: Path, source_id: str) -> Path:
    validate_source_id(source_id)
    return resolve_within_root(sources_root / ".locks", f"{source_id}.lock", must_exist=False)
