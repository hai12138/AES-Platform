"""File inventory: safe walk with limits, gitignore, interruption support."""

from __future__ import annotations

import hashlib
import os
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

from aes_inspector.model.types import FileEntry
from aes_inspector.scan.boundary import (
    DEFAULT_IGNORE_DIRS,
    ScanLimits,
    SecurityBoundary,
    _gitignore_match,
    is_binary_content,
    is_windows_reserved,
    permissions_risk,
    sensitive_kind,
)


@dataclass(frozen=True)
class ScanResult:
    files: list[FileEntry] = field(default_factory=list)
    content: dict[str, str] = field(default_factory=dict)
    skipped: list[dict[str, str]] = field(default_factory=list)
    partial: bool = False
    interrupt_reason: str = ""


class FileInventory:
    """Deterministic bounded walk of an untrusted project tree."""

    def __init__(
        self,
        boundary: SecurityBoundary,
        limits: ScanLimits | None = None,
        *,
        extra_ignore: list[str] | None = None,
        cancel_event: threading.Event | None = None,
    ) -> None:
        self.boundary = boundary
        self.limits = limits or ScanLimits()
        self.extra_ignore = list(extra_ignore or [])
        self.cancel_event = cancel_event

    def scan(self) -> ScanResult:
        root = self.boundary.root
        files: list[FileEntry] = []
        content: dict[str, str] = {}
        skipped: list[dict[str, str]] = []
        partial = False
        interrupt_reason = ""
        gitignore_patterns: list[str] = []
        total_bytes = 0

        for dirpath, dirnames, filenames in os.walk(root, followlinks=False):
            if self.cancel_event is not None and self.cancel_event.is_set():
                partial = True
                interrupt_reason = "cancel requested"
                break
            dirpath_path = Path(dirpath)
            depth = len(dirpath_path.relative_to(root).parts) if dirpath != str(root) else 0
            if depth > self.limits.max_depth:
                skipped.append({"path": dirpath, "reason": "max_depth"})
                dirnames[:] = []
                continue
            # Prune ignored directories.
            kept: list[str] = []
            for name in sorted(dirnames):
                if name in DEFAULT_IGNORE_DIRS or name in self.extra_ignore:
                    continue
                if _gitignore_match(
                    (dirpath_path.relative_to(root) / name).as_posix()
                    if dirpath != str(root)
                    else name,
                    gitignore_patterns,
                ):
                    continue
                kept.append(name)
            dirnames[:] = sorted(kept)

            for name in sorted(filenames):
                if self.cancel_event is not None and self.cancel_event.is_set():
                    partial = True
                    interrupt_reason = "cancel requested"
                    break
                if is_windows_reserved(name):
                    skipped.append({"path": name, "reason": "windows_reserved"})
                    continue
                path = dirpath_path / name
                rel = (
                    path.relative_to(root).as_posix()
                    if dirpath != str(root)
                    else name
                )
                if _gitignore_match(rel, gitignore_patterns):
                    continue
                # Symlink escape protection: resolved path must stay inside root.
                try:
                    resolved = path.resolve()
                except OSError:
                    skipped.append({"path": rel, "reason": "unresolvable"})
                    continue
                if not self.boundary.within_root(resolved):
                    skipped.append({"path": rel, "reason": "symlink_escape"})
                    continue
                if len(files) >= self.limits.max_files:
                    partial = True
                    interrupt_reason = "max_files"
                    break
                try:
                    stat = path.stat()
                except OSError:
                    skipped.append({"path": rel, "reason": "stat_failed"})
                    continue
                if stat.st_size > self.limits.max_file_bytes:
                    skipped.append({"path": rel, "reason": "max_file_bytes"})
                    continue
                if total_bytes + stat.st_size > self.limits.max_total_bytes:
                    partial = True
                    interrupt_reason = "max_total_bytes"
                    break
                raw, invalid_utf8 = self._read_bounded(path, rel, skipped)
                if raw is None:
                    continue
                total_bytes += len(raw)
                kind = sensitive_kind(rel)
                entry = FileEntry(
                    rel_path=rel,
                    size=len(raw),
                    is_binary=is_binary_content(raw),
                    invalid_utf8=invalid_utf8,
                    fingerprint=hashlib.sha256(raw).hexdigest(),
                    permissions_risk=permissions_risk(path),
                    is_sensitive=bool(kind),
                    sensitive_kind=kind,
                    language_hint=self._language_hint(rel),
                    depth=depth,
                )
                files.append(entry)
                if not entry.is_binary:
                    content[rel] = raw.decode("utf-8", errors="replace")
                # .gitignore files contribute patterns to the rest of the walk.
                if name == ".gitignore":
                    for line in raw.decode("utf-8", errors="replace").splitlines():
                        gitignore_patterns.append(line.strip())

            if self.cancel_event is not None and self.cancel_event.is_set():
                partial = True
                interrupt_reason = "cancel requested"
                break

        return ScanResult(
            files=files,
            content=content,
            skipped=skipped,
            partial=partial,
            interrupt_reason=interrupt_reason,
        )

    def _read_bounded(
        self,
        path: Path,
        rel: str,
        skipped: list[dict[str, str]],
    ) -> tuple[bytes | None, bool]:
        try:
            data = path.read_bytes()
        except OSError as exc:
            skipped.append({"path": rel, "reason": f"read_failed:{type(exc).__name__}"})
            return None, False
        invalid = False
        try:
            data.decode("utf-8")
        except UnicodeDecodeError:
            invalid = True
        return data, invalid

    @staticmethod
    def _language_hint(rel: str) -> str:
        suffix = rel.rsplit(".", 1)[-1].lower() if "." in rel else ""
        hints = {
            "py": "python",
            "js": "javascript",
            "ts": "typescript",
            "tsx": "typescript",
            "jsx": "javascript",
            "go": "go",
            "java": "java",
            "md": "markdown",
            "yaml": "yaml",
            "yml": "yaml",
            "json": "json",
            "toml": "toml",
            "sh": "shell",
            "html": "html",
            "ipynb": "notebook",
        }
        return hints.get(suffix, "")
