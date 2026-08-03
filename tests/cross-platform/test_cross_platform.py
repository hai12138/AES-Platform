"""Cross-platform path semantics and environment resolution."""

from __future__ import annotations

from pathlib import Path, PurePosixPath, PureWindowsPath

import pytest

from aes_core.config.model import default_aes_home
from aes_core.config.priority import env_to_config_map
from aes_core.paths import is_safe_relative, normalize_path
from aes_storage.engine import build_sqlite_url


def test_separator_agnostic_relative_checks() -> None:
    assert is_safe_relative("docs/readme.md") is True
    assert is_safe_relative("docs\\readme.md") is True
    assert is_safe_relative("..\\..\\evil") is False
    assert is_safe_relative("../evil") is False
    assert is_safe_relative("C:\\Windows\\x") is False


def test_pure_path_semantics_windows_and_posix() -> None:
    windows = PureWindowsPath("C:\\repo\\a\\..\\b")
    posix = PurePosixPath("/repo/a/../b")
    assert windows.parts[-1] == "b"
    assert posix.parts[-1] == "b"
    assert PureWindowsPath("..\\..\\x").parts[0] == ".."
    assert PurePosixPath("../../x").parts[0] == ".."


def test_normalize_path_handles_dots_and_dotdot(tmp_path: Path) -> None:
    target = tmp_path / "sub" / "file.txt"
    normalized = normalize_path(tmp_path / "sub" / ".." / "sub" / "file.txt")
    assert normalized == target


def test_default_aes_home_respects_aes_home_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("AES_HOME", str(tmp_path / "custom-aes"))
    assert default_aes_home() == tmp_path / "custom-aes"


def test_default_aes_home_uses_data_dir_file_in_frozen_mode(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import sys

    exe_dir = tmp_path / "app"
    exe_dir.mkdir()
    (exe_dir / "data-dir.txt").write_text(str(tmp_path / "data"), encoding="utf-8")
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "executable", str(exe_dir / "aes.exe"), raising=False)
    try:
        assert default_aes_home() == tmp_path / "data"
    finally:
        monkeypatch.delattr(sys, "frozen", raising=False)
        monkeypatch.delattr(sys, "executable", raising=False)


def test_sqlite_url_uses_forward_slashes_everywhere(tmp_path: Path) -> None:
    url = build_sqlite_url(tmp_path / "db" / "data.sqlite3")
    assert "\\" not in url
    assert url.startswith("sqlite:///")


def test_env_mapping_is_separator_and_case_insensitive(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("AES_STORAGE_URL", "sqlite:///C:/data/aes.sqlite3")
    mapping = env_to_config_map()
    assert mapping["storage_url"].startswith("sqlite:///")
