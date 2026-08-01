"""Unit tests for path normalization and traversal protection."""

from __future__ import annotations

from pathlib import Path

import pytest

from aes_core.errors import ErrorCode, PathSafetyError
from aes_core.paths import (
    _strip_extended_prefix,
    is_safe_relative,
    is_within_root,
    normalize_path,
    resolve_within_root,
    safe_join,
)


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


def test_strip_extended_prefix_normalizes_mixed_windows_forms() -> None:
    """Windows ``Path.resolve(strict=False)`` returns ``\\\\?\\C:\\...`` for
    existing paths and ``C:\\...`` for non-existing ones.  A concurrent mkdir
    between the two internal resolves can produce mixed forms; the stripped
    forms must be comparable so containment checks never false-positive.
    """
    plain = Path(r"C:\Users\demo\AppData\Local\Temp\aes\sources\.locks")
    extended = Path(r"\\?\C:\Users\demo\AppData\Local\Temp\aes\sources\.locks")
    assert _strip_extended_prefix(plain) == _strip_extended_prefix(extended)
    unc_extended = Path(r"\\?\UNC\server\share\sources")
    assert _strip_extended_prefix(unc_extended) == Path(r"\\server\share\sources")


def test_resolve_within_root_consistent_before_and_after_mkdir(tmp_path: Path) -> None:
    """The same candidate resolves consistently whether or not the parent
    directory already exists at check time (the lock-path race scenario)."""
    locks = tmp_path / "sources" / ".locks"
    before = resolve_within_root(locks, "ai-agent-book.lock", must_exist=False)
    locks.mkdir(parents=True)
    after = resolve_within_root(locks, "ai-agent-book.lock", must_exist=False)
    assert before == after == locks / "ai-agent-book.lock"
