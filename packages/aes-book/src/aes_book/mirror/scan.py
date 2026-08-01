"""Deterministic snapshot tree scanning and hashing."""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

from aes_book.errors import SyncError
from aes_book.model import FileManifestEntry, FileType
from aes_book.policy.ai_agent_book import BookSourcePolicy, classify_file
from aes_core.errors import ErrorCode
from aes_core.paths import is_safe_relative

CONTROL_CHAR_RE = re.compile(r"[\x00-\x1f]")
WINDOWS_RESERVED = {
    "CON", "PRN", "AUX", "NUL",
    "COM1", "COM2", "COM3", "COM4", "COM5", "COM6", "COM7", "COM8", "COM9",
    "LPT1", "LPT2", "LPT3", "LPT4", "LPT5", "LPT6", "LPT7", "LPT8", "LPT9",
}

_EXT_TYPE: dict[str, FileType] = {
    ".md": FileType.MARKDOWN,
    ".markdown": FileType.MARKDOWN,
    ".py": FileType.CODE,
    ".js": FileType.CODE,
    ".ts": FileType.CODE,
    ".rs": FileType.CODE,
    ".go": FileType.CODE,
    ".java": FileType.CODE,
    ".c": FileType.CODE,
    ".cpp": FileType.CODE,
    ".h": FileType.CODE,
    ".sh": FileType.CODE,
    ".bash": FileType.CODE,
    ".ps1": FileType.CODE,
    ".json": FileType.DATA,
    ".yaml": FileType.DATA,
    ".yml": FileType.DATA,
    ".toml": FileType.DATA,
    ".csv": FileType.DATA,
    ".tsv": FileType.DATA,
    ".xml": FileType.DATA,
    ".svg": FileType.IMAGE,
    ".png": FileType.IMAGE,
    ".jpg": FileType.IMAGE,
    ".jpeg": FileType.IMAGE,
    ".gif": FileType.IMAGE,
    ".webp": FileType.IMAGE,
    ".pdf": FileType.DOCUMENT,
    ".tex": FileType.DOCUMENT,
    ".txt": FileType.DOCUMENT,
    ".rst": FileType.DOCUMENT,
}


def _validate_rel_path(rel_path: str) -> None:
    if not is_safe_relative(rel_path):
        raise SyncError(
            ErrorCode.PATH_TRAVERSAL,
            f"unsafe relative path in snapshot: {rel_path!r}",
        )
    if CONTROL_CHAR_RE.search(rel_path):
        raise SyncError(
            ErrorCode.PATH_TRAVERSAL,
            f"control characters in snapshot path: {rel_path!r}",
        )
    for part in rel_path.split("/"):
        base, _, _ = part.partition(".")
        upper = part.upper()
        base_upper = base.upper()
        if upper in WINDOWS_RESERVED or base_upper in WINDOWS_RESERVED or upper.rstrip(" .") != upper:
            raise SyncError(
                ErrorCode.PATH_TRAVERSAL,
                f"malicious or platform-unsafe path segment in snapshot: {part!r}",
            )


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _file_type(rel_path: str) -> FileType:
    suffix = Path(rel_path).suffix.lower()
    return _EXT_TYPE.get(suffix, FileType.OTHER)


def scan_snapshot_tree(
    files_dir: Path,
    policy: BookSourcePolicy = BookSourcePolicy(),
) -> list[FileManifestEntry]:
    """Scan an exported tree into a sorted manifest with path validation."""
    entries: list[FileManifestEntry] = []
    for path in sorted(files_dir.rglob("*")):
        if not path.is_file():
            continue
        rel_path = path.relative_to(files_dir).as_posix()
        _validate_rel_path(rel_path)
        canonical, translation = classify_file(rel_path, policy)
        entries.append(
            FileManifestEntry(
                rel_path=rel_path,
                size=path.stat().st_size,
                sha256=file_sha256(path),
                file_type=_file_type(rel_path),
                is_canonical=canonical,
                is_translation=translation,
            )
        )
    entries.sort(key=lambda entry: entry.rel_path)
    return entries


def content_hash(entries: list[FileManifestEntry]) -> str:
    """Deterministic snapshot content hash over the sorted manifest."""
    digest = hashlib.sha256()
    for entry in sorted(entries, key=lambda item: item.rel_path):
        digest.update(f"{entry.rel_path}\0{entry.sha256}\0{entry.size}\n".encode("utf-8"))
    return digest.hexdigest()


def manifest_hash(entries: list[FileManifestEntry]) -> str:
    payload = json.dumps(
        [entry.to_dict() for entry in entries],
        ensure_ascii=False,
        sort_keys=True,
    ).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()
