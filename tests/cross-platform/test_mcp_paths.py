"""S11 cross-platform path safety tests."""

from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest

from aes_adapters.config import ConfigError, resolve_safe


def test_relative_and_absolute_candidates(tmp_path: Path) -> None:
    base = tmp_path / "base"
    base.mkdir()
    target = resolve_safe(base, "a/b/c.txt")
    assert target == (base / "a" / "b" / "c.txt")
    absolute = resolve_safe(base, str(base / "x.txt"))
    assert absolute == base / "x.txt"


def test_mixed_separator_traversal_rejected(tmp_path: Path) -> None:
    base = tmp_path / "base"
    base.mkdir()
    with pytest.raises(ConfigError):
        resolve_safe(base, "..\\escape.txt")
    with pytest.raises(ConfigError):
        resolve_safe(base, "sub/../../escape.txt")


def test_windows_reserved_names_rejected() -> None:
    base = Path(".").resolve()
    for name in ("CON.txt", "PRN", "NUL.log", "COM1.txt"):
        with pytest.raises(ConfigError):
            resolve_safe(base, name)


def test_managed_block_markers_platform_stable(tmp_path: Path) -> None:
    from aes_adapters.config import extract_managed_block, upsert_managed_block

    text = "# project" + os.linesep + "user content" + os.linesep
    updated = upsert_managed_block(text, "agents-md", "aes usage")
    block, remainder = extract_managed_block(updated, "agents-md")
    assert block is not None
    assert "user content" in remainder
    assert updated.count("AES-MANAGED-BEGIN") == 1
