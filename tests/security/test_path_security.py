"""Security tests: traversal, symlink escape and safe joins."""

from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest

from aes_core.errors import ErrorCode, PathSafetyError
from aes_core.paths import resolve_within_root, safe_join


def test_traversal_variants_rejected(tmp_path: Path) -> None:
    attempts = ["../evil", "..\\evil", "../../../etc/passwd"]
    for attempt in attempts:
        with pytest.raises(PathSafetyError) as exc_info:
            resolve_within_root(tmp_path, attempt)
        assert exc_info.value.code is ErrorCode.PATH_OUTSIDE_ROOT


def test_nested_dotdot_within_root_is_allowed(tmp_path: Path) -> None:
    inner = tmp_path / "a" / "b"
    inner.mkdir(parents=True)
    resolved = resolve_within_root(tmp_path, "a/../a/b/file.txt")
    assert resolved == tmp_path / "a" / "b" / "file.txt"


def test_absolute_escape_rejected(tmp_path: Path) -> None:
    if sys.platform == "win32":
        target = "C:/Windows/system32"
    else:
        target = "/etc/passwd"
    with pytest.raises(PathSafetyError):
        resolve_within_root(tmp_path, target)


def test_symlink_escape_rejected(tmp_path: Path) -> None:
    outside = tmp_path / "outside-dir"
    outside.mkdir()
    (outside / "secret.txt").write_text("secret", encoding="utf-8")
    link = tmp_path / "innocent-link"
    try:
        os.symlink(outside, link)
    except (OSError, NotImplementedError) as exc:  # Windows may lack privileges
        pytest.skip(f"cannot create symlink on this platform: {exc}")
    with pytest.raises(PathSafetyError) as exc_info:
        resolve_within_root(tmp_path, link / "secret.txt")
    assert exc_info.value.code is ErrorCode.PATH_SYMLINK_ESCAPE


def test_symlink_inside_root_is_allowed(tmp_path: Path) -> None:
    real = tmp_path / "real"
    real.mkdir()
    (real / "file.txt").write_text("ok", encoding="utf-8")
    link = tmp_path / "link"
    try:
        os.symlink(real, link)
    except (OSError, NotImplementedError) as exc:
        pytest.skip(f"cannot create symlink on this platform: {exc}")
    resolved = resolve_within_root(tmp_path, link / "file.txt")
    assert resolved == real / "file.txt"


def test_safe_join_rejects_escape(tmp_path: Path) -> None:
    with pytest.raises(PathSafetyError):
        safe_join(tmp_path, "docs", "..", "..", "escape")
    with pytest.raises(PathSafetyError):
        safe_join(tmp_path, "..")
