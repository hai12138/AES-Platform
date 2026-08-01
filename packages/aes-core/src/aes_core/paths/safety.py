"""Path helpers that reject traversal and symlink escapes."""

from __future__ import annotations

import os
from pathlib import Path

from aes_core.errors import ErrorCode, PathSafetyError


def normalize_path(value: str | Path) -> Path:
    """Return an absolute, normalized path without resolving symlinks."""
    path = Path(value).expanduser()
    if not path.is_absolute():
        path = Path.cwd() / path
    return Path(os.path.normpath(str(path)))


def is_within_root(root: str | Path, candidate: str | Path) -> bool:
    try:
        resolve_within_root(root, candidate, must_exist=False)
        return True
    except PathSafetyError:
        return False


def _strip_extended_prefix(path: Path) -> Path:
    """Normalize a Windows resolved path so containment checks are stable.

    On Windows, ``Path.resolve(strict=False)`` returns an extended-length path
    (``\\\\?\\C:\\...``) when the target exists, but a plain path (``C:\\...``)
    when it does not.  A concurrent filesystem change between two ``resolve``
    calls inside one check can therefore produce mixed forms and a false
    symlink-escape verdict.  Stripping the prefix makes the comparison
    consistent without weakening the symlink check itself.
    """
    text = os.path.normpath(str(path))
    if os.name == "nt":
        if text.startswith("\\\\?\\UNC\\"):
            text = "\\\\" + text[len("\\\\?\\UNC\\") :]
        elif text.startswith("\\\\?\\"):
            text = text[4:]
    return Path(text)


def resolve_within_root(
    root: str | Path,
    candidate: str | Path,
    *,
    must_exist: bool = False,
) -> Path:
    """Resolve `candidate` relative to `root` and guarantee it stays inside `root`.

    * absolute candidates are allowed only when they normalize inside root;
    * `..` segments that escape root are rejected;
    * symlinks are resolved and must land inside root.
    """
    root_abs = normalize_path(root)
    candidate_path = Path(candidate).expanduser()
    if not candidate_path.is_absolute():
        candidate_abs = root_abs / candidate_path
    else:
        candidate_abs = candidate_path
    candidate_abs = Path(os.path.normpath(str(candidate_abs)))

    if candidate_abs == root_abs:
        resolved = candidate_abs
    elif root_abs not in candidate_abs.parents:
        raise PathSafetyError(
            ErrorCode.PATH_OUTSIDE_ROOT,
            f"path {candidate} escapes configured root {root}",
            details={"root": str(root_abs), "candidate": str(candidate_abs)},
        )
    else:
        resolved = candidate_abs

    try:
        real_root = root_abs.resolve(strict=False)
        real_candidate = resolved.resolve(strict=must_exist)
    except OSError as exc:
        raise PathSafetyError(
            ErrorCode.PATH_TRAVERSAL,
            f"failed to resolve path {candidate}: {exc}",
            details={"candidate": str(candidate)},
            cause=exc,
        ) from exc

    real_root = _strip_extended_prefix(real_root)
    real_candidate = _strip_extended_prefix(real_candidate)
    if real_candidate != real_root and real_root not in real_candidate.parents:
        raise PathSafetyError(
            ErrorCode.PATH_SYMLINK_ESCAPE,
            f"path {candidate} resolves outside root through symlinks",
            details={"root": str(real_root), "resolved": str(real_candidate)},
        )
    if must_exist and not resolved.exists():
        raise PathSafetyError(
            ErrorCode.PATH_NOT_FOUND,
            f"path {candidate} does not exist",
            details={"candidate": str(candidate)},
        )
    return resolved


def safe_join(root: str | Path, *parts: str | Path) -> Path:
    """Join parts under root with traversal protection."""
    if not parts:
        return normalize_path(root)
    return resolve_within_root(root, Path(*parts))


def is_safe_relative(relative: str | Path) -> bool:
    """True when the relative path neither escapes via '..' nor is absolute."""
    value = str(relative).replace("\\", "/")
    if value.startswith("/") or value.startswith("~") or ":" in value.split("/")[0]:
        return False
    parts = [p for p in value.split("/") if p not in ("", ".")]
    if any(p == ".." for p in parts):
        return False
    return True
