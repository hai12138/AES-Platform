"""Safe configuration file reading/writing, managed blocks and diffs (S11 §27)."""

from __future__ import annotations

import difflib
import json
import os
import re
from pathlib import Path
from typing import Any

import yaml

from aes_core.fs.atomic import AtomicFileWriter

MANAGED_BEGIN = re.compile(r"<!--\s*AES-MANAGED-BEGIN:([A-Za-z0-9_-]+)\s*-->")
MANAGED_END = re.compile(r"<!--\s*AES-MANAGED-END:([A-Za-z0-9_-]+)\s*-->")

WINDOWS_RESERVED = {
    "CON", "PRN", "AUX", "NUL",
    *(f"COM{i}" for i in range(1, 10)),
    *(f"LPT{i}" for i in range(1, 10)),
}


class ConfigError(ValueError):
    pass


def _read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def parse_config(path: Path) -> dict[str, Any]:
    """Parse a JSON/YAML/TOML config file with a formal parser."""
    suffix = path.suffix.lower()
    text = _read_text(path)
    try:
        if suffix in (".json",):
            data = json.loads(text)
        elif suffix in (".yaml", ".yml", ".mdc"):
            data = yaml.safe_load(text) or {}
        elif suffix in (".toml",):
            try:
                import tomllib
            except ImportError:  # pragma: no cover
                import tomli as tomllib  # type: ignore[no-redef]
            data = tomllib.loads(text)
        else:
            raise ConfigError(f"unsupported config format {suffix!r}")
    except (json.JSONDecodeError, yaml.YAMLError, ConfigError) as exc:
        raise ConfigError(f"{path}: config parse failed: {exc}") from exc
    if not isinstance(data, dict):
        raise ConfigError(f"{path}: expected a mapping at the top level")
    return data


def parseable(path: Path) -> bool:
    try:
        parse_config(path)
        return True
    except ConfigError:
        return False


def serialize_config(path: Path, data: dict[str, Any]) -> str:
    suffix = path.suffix.lower()
    if suffix in (".json",):
        return json.dumps(data, indent=2, ensure_ascii=False) + "\n"
    if suffix in (".yaml", ".yml", ".mdc"):
        return yaml.safe_dump(data, sort_keys=False, allow_unicode=True)
    raise ConfigError(f"cannot serialize {suffix!r}")


def extract_managed_block(text: str, block_id: str) -> tuple[str | None, str | None]:
    """Return (existing_block_content, remainder_without_block)."""
    lines = text.splitlines(keepends=True)
    begin_idx = end_idx = None
    for idx, line in enumerate(lines):
        match = MANAGED_BEGIN.match(line.strip())
        if match and match.group(1) == block_id:
            begin_idx = idx
    if begin_idx is None:
        return None, text
    for idx in range(begin_idx, len(lines)):
        match = MANAGED_END.match(lines[idx].strip())
        if match and match.group(1) == block_id:
            end_idx = idx
            break
    if end_idx is None:
        raise ConfigError(f"unterminated managed block {block_id!r}")
    block = "".join(lines[begin_idx : end_idx + 1])
    remainder = "".join(lines[:begin_idx] + lines[end_idx + 1 :])
    return block, remainder


def render_managed_block(block_id: str, content: str) -> str:
    inner = content if content.endswith("\n") else content + "\n"
    return (
        f"<!-- AES-MANAGED-BEGIN:{block_id} -->\n"
        f"{inner}"
        f"<!-- AES-MANAGED-END:{block_id} -->\n"
    )


def upsert_managed_block(text: str, block_id: str, content: str) -> str:
    """Replace the managed block if present, else append. Preserves user text."""
    rendered = render_managed_block(block_id, content)
    existing, remainder = extract_managed_block(text, block_id)
    if existing is None:
        base = text if text.endswith("\n") else text + "\n"
        return base + rendered
    return remainder.rstrip() + "\n\n" + rendered if remainder.strip() else rendered


def remove_managed_block(text: str, block_id: str) -> str:
    existing, remainder = extract_managed_block(text, block_id)
    if existing is None:
        return text
    return remainder


def managed_block_hash(text: str, block_id: str) -> str:
    block, _ = extract_managed_block(text, block_id)
    if block is None:
        return ""
    import hashlib

    return hashlib.sha256(block.encode("utf-8")).hexdigest()


def diff_text(old: str, new: str, *, label: str = "config") -> str:
    return "".join(
        difflib.unified_diff(
            old.splitlines(keepends=True),
            new.splitlines(keepends=True),
            fromfile=f"before/{label}",
            tofile=f"after/{label}",
        )
    )


def resolve_safe(base: Path, candidate: str, *, allow_existing_symlink: bool = False) -> Path:
    """Resolve a path under base, rejecting traversal and symlink escapes."""
    base = base.expanduser().resolve()
    target = (base / candidate).expanduser()
    if target.exists() or target.is_symlink():
        resolved = target.resolve()
        if resolved != base and base not in resolved.parents:
            raise ConfigError(f"path escapes the base directory: {candidate}")
        if not allow_existing_symlink and target.is_symlink():
            raise ConfigError(f"symlink/junction not allowed at {candidate}")
    else:
        resolved = target
        if ".." in candidate.split("/") or ".." in candidate.split(os.sep):
            raise ConfigError(f"path traversal rejected: {candidate}")
        # Check existing ancestors (symlinks/junctions) for escape.
        current = target.parent
        while current != base and current != current.parent:
            if current.exists():
                real = current.resolve()
                if real != current:
                    if real != base and base not in real.parents:
                        raise ConfigError(
                            f"symlink/junction ancestor escapes the base: {current}"
                        )
            current = current.parent
    name = resolved.name.upper()
    stem = name.split(".")[0]
    if stem in WINDOWS_RESERVED:
        raise ConfigError(f"windows reserved name rejected: {candidate}")
    return resolved


def check_symlink_escape(root: Path, path: Path) -> None:
    """Verify every existing ancestor of path stays inside root."""
    current = path.parent
    while current != root and current != current.parent:
        if current.is_symlink():
            real = current.resolve()
            if real != root and root not in real.parents:
                raise ConfigError(f"symlink ancestor escapes root: {current}")
        current = current.parent


def atomic_write_text(path: Path, content: str) -> None:
    with AtomicFileWriter(path, encoding="utf-8") as writer:
        writer.write(content)
