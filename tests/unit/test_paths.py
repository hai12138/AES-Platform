"""Unit tests for path normalization and traversal protection."""

from __future__ import annotations

from pathlib import Path

import pytest

from aes_core.errors import ErrorCode, PathSafetyError
from aes_core.paths import is_safe_relative, is_within_root, normalize_path, resolve_within_root, safe_join


def test_normalize_path(tmp_path: Path) -> None:
    assert normalize_path(tmp_path) == tmp_path.resolve()
    assert normalize_path(str(tmp_path) + "/../" + tmp_path.name) == tmp_path.resolve()


def test_resolve_within_root_allows_inner_paths(tmp_path: Path) -> None:
    inner = resolve_within_root(tmp_path, "docs/readme.md")
    assert inner == tmp_path / "docs" / "readme.md"
    assert is_within_root(tmp_path, "docs/readme.md")


def test_traversal_rejected(tmp_path: Path) -> None:
    with pytest.raises(PathSafetyError) as exc_info:
        resolve_within_root(tmp_path, "../outside.txt")
    assert exc_info.value.code is ErrorCode.PATH_OUTSIDE_ROOT
    assert not is_within_root(tmp_path, "../outside.txt")


def test_absolute_outside_rejected(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    if Path("C:/Windows").exists():
        with pytest.raises(PathSafetyError):
            resolve_within_root(tmp_path, "C:/Windows/system32")
    else:
        with pytest.raises(PathSafetyError):
            resolve_within_root(tmp_path, "/etc/passwd")


def test_safe_join(tmp_path: Path) -> None:
    assert safe_join(tmp_path, "a", "b.txt") == tmp_path / "a" / "b.txt"
    with pytest.raises(PathSafetyError):
        safe_join(tmp_path, "..", "escape")


def test_is_safe_relative() -> None:
    assert is_safe_relative("docs/readme.md") is True
    assert is_safe_relative("docs\\readme.md") is True
    assert is_safe_relative("../escape.md") is False
    assert is_safe_relative("..\\escape.md") is False
    assert is_safe_relative("/etc/passwd") is False
