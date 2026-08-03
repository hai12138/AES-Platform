"""S13 cross-platform path handling tests."""

from __future__ import annotations

from pathlib import Path

from aes_api.dirs import resolve_dirs
from aes_api.security import sha256_hex


def test_dirs_with_unicode_and_spaces(tmp_path: Path) -> None:
    root = tmp_path / "安装 路径" / "with space"
    dirs = resolve_dirs(install_root=root)
    dirs.ensure()
    assert dirs.logs.is_dir()
    assert dirs.data.is_dir()


def test_session_token_hash_never_plaintext() -> None:
    token = "super-secret-session-token"
    assert sha256_hex(token) != token
    assert len(sha256_hex(token)) == 64
