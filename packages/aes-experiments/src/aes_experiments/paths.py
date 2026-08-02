"""Experiment-domain path safety helpers (S5)."""

from __future__ import annotations

import re

WINDOWS_RESERVED = {
    "CON", "PRN", "AUX", "NUL",
    "COM1", "COM2", "COM3", "COM4", "COM5", "COM6", "COM7", "COM8", "COM9",
    "LPT1", "LPT2", "LPT3", "LPT4", "LPT5", "LPT6", "LPT7", "LPT8", "LPT9",
}
CONTROL_CHAR_RE = re.compile(r"[\x00-\x1f]")


def validate_platform_safe_segment(segment: str) -> bool:
    """True when a single path segment is safe on Windows and POSIX."""
    if not segment or segment in (".", ".."):
        return False
    if CONTROL_CHAR_RE.search(segment):
        return False
    if "/" in segment or "\\" in segment:
        return False
    upper = segment.upper()
    base = segment.partition(".")[0].upper()
    if upper in WINDOWS_RESERVED or base in WINDOWS_RESERVED:
        return False
    if upper != upper.rstrip(" ."):
        return False
    return True


def validate_platform_safe_relative(relative: str) -> bool:
    """True when every segment of a relative path is platform-safe."""
    normalized = relative.replace("\\", "/")
    if normalized.startswith("/") or ":" in normalized.split("/")[0]:
        return False
    parts = [part for part in normalized.split("/") if part not in ("", ".")]
    if any(part == ".." for part in parts):
        return False
    return all(validate_platform_safe_segment(part) for part in parts)
