"""S13 unit tests: portable dirs, settings and secret references."""

from __future__ import annotations

from pathlib import Path

from aes_api.dirs import resolve_dirs


def test_portable_dirs_contained(tmp_path: Path) -> None:
    root = tmp_path / "portable"
    dirs = resolve_dirs(install_root=root, mode="portable")
    dirs.ensure()
    assert dirs.mode == "portable"
    assert dirs.data.is_relative_to(root)
    assert dirs.logs.is_relative_to(root)
    assert dirs.cache.is_relative_to(root)


def test_standard_dirs_separate(tmp_path: Path) -> None:
    dirs = resolve_dirs(install_root=tmp_path / "install")
    dirs.ensure()
    assert dirs.install == tmp_path / "install"
    assert dirs.backups != dirs.temporary
    assert dirs.artifacts != dirs.cache
