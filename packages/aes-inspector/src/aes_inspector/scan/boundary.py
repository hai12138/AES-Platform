"""Security boundary and scan limits for untrusted project input."""

from __future__ import annotations

import fnmatch
import os
import re
from dataclasses import dataclass
from pathlib import Path

from aes_inspector.errors import scan_boundary


DEFAULT_IGNORE_DIRS = {
    ".git",
    "node_modules",
    "__pycache__",
    ".venv",
    "venv",
    "env",
    "dist",
    "build",
    ".pytest_cache",
    ".mypy_cache",
    ".ruff_cache",
    ".tox",
    ".nox",
    ".eggs",
    "*.egg-info",
    ".idea",
    ".vscode",
    ".next",
    ".turbo",
    "coverage",
    ".coverage",
    "target",
    ".gradle",
}

WINDOWS_RESERVED = {
    "CON", "PRN", "AUX", "NUL",
    *[f"COM{i}" for i in range(1, 10)],
    *[f"LPT{i}" for i in range(1, 10)],
}

SENSITIVE_FILE_PATTERNS = {
    ".env": "env",
    ".env.*": "env",
    "*.pem": "private-key",
    "*.key": "private-key",
    "*.pfx": "private-key",
    "*.p12": "private-key",
    "*.jks": "keystore",
    "id_rsa": "private-key",
    "id_dsa": "private-key",
    "id_ed25519": "private-key",
    ".npmrc": "registry-credentials",
    ".pypirc": "registry-credentials",
    ".netrc": "credentials",
    "credentials.json": "credentials",
    "service-account.json": "credentials",
    ".aws/credentials": "credentials",
    ".ssh/config": "ssh-config",
    "secrets.yaml": "secrets",
    "secrets.yml": "secrets",
}


@dataclass(frozen=True)
class ScanLimits:
    max_files: int = 20000
    max_depth: int = 40
    max_file_bytes: int = 2 * 1024 * 1024
    max_total_bytes: int = 200 * 1024 * 1024
    file_timeout_ms: int = 2000


def _gitignore_match(rel_path: str, patterns: list[str]) -> bool:
    parts = rel_path.split("/")
    for pattern in patterns:
        pattern = pattern.strip()
        if not pattern or pattern.startswith("#"):
            continue
        if pattern.startswith("!"):
            continue  # negation not supported in the safe subset
        if pattern.endswith("/"):
            pattern = pattern.rstrip("/")
            if any(fnmatch.fnmatch(part, pattern) for part in parts):
                return True
        if fnmatch.fnmatch(rel_path, pattern) or any(
            fnmatch.fnmatch(part, pattern) for part in parts
        ):
            return True
    return False


class SecurityBoundary:
    """Normalize + contain every path operation inside the project root."""

    def __init__(self, root: str | Path) -> None:
        self.root = Path(root).expanduser().resolve()
        if not self.root.is_dir():
            raise scan_boundary(f"project root is not a directory: {self.root}")

    def safe_relative(self, candidate: Path) -> str:
        candidate = candidate.resolve()
        try:
            rel = candidate.relative_to(self.root)
        except ValueError as exc:
            raise scan_boundary(
                f"path escapes project root: {candidate}"
            ) from exc
        return rel.as_posix()

    def within_root(self, candidate: Path) -> bool:
        try:
            self.safe_relative(candidate)
            return True
        except Exception:
            return False


def is_windows_reserved(name: str) -> bool:
    stem = name.split(".")[0].upper()
    return stem in WINDOWS_RESERVED


def sensitive_kind(rel_path: str) -> str:
    """Return the sensitive-file kind for a path, or '' when not sensitive."""
    lowered = rel_path.lower()
    for pattern, kind in SENSITIVE_FILE_PATTERNS.items():
        if fnmatch.fnmatch(lowered, pattern) or rel_path.endswith(pattern):
            return kind
    return ""


def is_binary_content(data: bytes) -> bool:
    return b"\x00" in data[:8192]


def permissions_risk(path: Path) -> bool:
    """World-writable or group-writable permission risk (POSIX semantics)."""
    try:
        mode = path.stat().st_mode
        return bool(mode & 0o022)
    except OSError:
        return False
