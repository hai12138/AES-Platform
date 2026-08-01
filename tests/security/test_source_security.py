"""S2 security: hooks, submodules, scripts, malicious names, symlinks, resources."""

from __future__ import annotations

import os
import shutil
from pathlib import Path

import pytest

from aes_book.errors import SourceUrlError, SyncError
from aes_book.fixtures import GitFixtureBuilder, build_ai_agent_book_like_fixture
from aes_book.mirror import layout
from aes_book.mirror.manager import MirrorManager
from aes_book.policy import default_ai_agent_book_definition
from aes_book.storage.repository import SourceRepository
from aes_core.errors import ErrorCode
from aes_storage.engine import build_sqlite_url, open_storage
from aes_storage.migrate import upgrade_to_head


@pytest.fixture
def manager(tmp_path: Path) -> MirrorManager:
    url = build_sqlite_url(tmp_path / "aes.sqlite3")
    upgrade_to_head(url)
    handle = open_storage(url)
    yield MirrorManager(tmp_path / "sources", SourceRepository(handle))
    handle.close()


def _definition(fixture: GitFixtureBuilder):
    return default_ai_agent_book_definition(
        pinned_branch="main",
        repository_url=str(fixture.root),
    )


def test_git_hooks_are_never_executed(manager: MirrorManager, tmp_path: Path) -> None:
    fixture = build_ai_agent_book_like_fixture(tmp_path / "fixture")
    marker = tmp_path / "hook-ran.txt"
    fixture.create_hook(
        "post-checkout",
        f"#!/bin/sh\necho pwned > {marker}\n",
    )
    fixture.create_hook(
        "post-commit",
        f"#!/bin/sh\necho pwned-commit > {marker}\n",
    )
    manager.sync(_definition(fixture))
    assert not marker.exists(), "repository hooks must never execute"


def test_submodules_are_not_initialized(manager: MirrorManager, tmp_path: Path) -> None:
    fixture = build_ai_agent_book_like_fixture(tmp_path / "fixture")
    fixture.write(
        ".gitmodules",
        "[submodule \"ext\"]\n\tpath = ext\n\turl = https://example.com/ext.git\n",
    )
    fixture._run(
        ["update-index", "--add", "--cacheinfo", "160000,0123456789abcdef0123456789abcdef01234567,ext"]
    )
    fixture.commit("add gitlink")
    result = manager.sync(_definition(fixture))
    files = [
        entry.rel_path
        for entry in manager.repository.snapshot_files(result.snapshot.snapshot_id)
    ]
    assert "ext" not in files
    assert not any(path.startswith("ext/") for path in files)
    snapshot_dir = layout.snapshot_dir(
        layout.source_root(manager.sources_root, "ai-agent-book"),
        result.snapshot.commit_sha,
    )
    assert not (snapshot_dir / ".git").exists()


def test_repository_scripts_are_never_executed(manager: MirrorManager, tmp_path: Path) -> None:
    fixture = build_ai_agent_book_like_fixture(tmp_path / "fixture")
    marker = tmp_path / "script-ran.txt"
    fixture.write(
        "scripts/evil.py",
        f"open({str(marker)!r}, 'w').write('pwned')\n",
    )
    fixture.commit("add evil script")
    manager.sync(_definition(fixture))
    assert not marker.exists()


@pytest.mark.skipif(
    not hasattr(os, "symlink"),
    reason="platform does not support os.symlink",
)
def test_symlink_escape_is_rejected(manager: MirrorManager, tmp_path: Path) -> None:
    outside = tmp_path / "outside-secret.txt"
    outside.write_text("secret", encoding="utf-8")
    fixture = build_ai_agent_book_like_fixture(tmp_path / "fixture")
    try:
        os.symlink(outside, fixture.root / "escape-link")
    except OSError as exc:
        if os.name == "nt":
            pytest.skip(f"Windows lacks symlink permission (Developer Mode/admin): {exc}")
        raise
    fixture._run(["add", "escape-link"])
    fixture.commit("add escaping symlink")
    with pytest.raises(SyncError) as exc_info:
        manager.sync(_definition(fixture))
    assert exc_info.value.code in (ErrorCode.SYNC_FAILED, ErrorCode.PATH_TRAVERSAL)


def test_symlink_capability_preflight(tmp_path: Path) -> None:
    """Detect Windows Developer Mode / symlink permission before symlink tests.

    On Windows without Developer Mode or admin privileges os.symlink raises
    WinError 1314; the preflight reports the exact reason instead of silently
    skipping the security assertions. Rerun on a capable environment with:
      uv run pytest tests/security -k symlink -v
    """
    if os.name != "nt":
        pytest.skip("symlink preflight targets Windows only")
    probe = tmp_path / "probe"
    target = tmp_path / "target"
    target.write_text("x", encoding="utf-8")
    try:
        os.symlink(target, probe)
    except OSError as exc:
        pytest.skip(
            f"Windows lacks symlink permission (enable Developer Mode or run as admin): {exc}"
        )
    assert probe.is_symlink()


def test_insufficient_disk_space_blocks_sync(
    manager: MirrorManager, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    fixture = build_ai_agent_book_like_fixture(tmp_path / "fixture")

    class _TinyUsage:
        free = 1

    monkeypatch.setattr(shutil, "disk_usage", lambda _path: _TinyUsage())
    with pytest.raises(SyncError) as exc_info:
        manager.sync(_definition(fixture))
    assert "insufficient free disk space" in str(exc_info.value)


def test_malicious_source_ids_rejected() -> None:
    for bad in ("../escape", "a/b", "..", "a\\b", ""):
        with pytest.raises(SourceUrlError):
            layout.validate_source_id(bad)


def test_windows_reserved_device_name_rejected() -> None:
    from aes_book.mirror.scan import _validate_rel_path

    # The scanner validates names in pure string space, so the check runs on
    # every platform; on Windows the names would additionally be rejected by
    # the filesystem itself, which is why the source tree must never contain
    # them in the first place.
    for path in ("CON", "CON.txt", "book/CON.txt", "NUL", "chapter1/COM1", "COM1.txt"):
        with pytest.raises(SyncError) as exc_info:
            _validate_rel_path(path)
        assert exc_info.value.code is ErrorCode.PATH_TRAVERSAL


def test_failed_sync_leaves_no_staging_directories(
    manager: MirrorManager, tmp_path: Path
) -> None:
    fixture = build_ai_agent_book_like_fixture(tmp_path / "fixture")
    definition = default_ai_agent_book_definition(
        pinned_commit="f" * 40,
        repository_url=str(fixture.root),
    )
    with pytest.raises(SyncError):
        manager.sync(definition)
    source_dir = layout.source_root(manager.sources_root, "ai-agent-book")
    assert not list(layout.snapshots_dir(source_dir).glob(".staging-*"))


def test_no_files_written_outside_sources_root(manager: MirrorManager, tmp_path: Path) -> None:
    fixture = build_ai_agent_book_like_fixture(tmp_path / "fixture")
    manager.sync(_definition(fixture))
    sources_root = manager.sources_root.resolve()
    for path in tmp_path.rglob("*"):
        resolved = path.resolve()
        if resolved == sources_root or sources_root in resolved.parents:
            continue
        # Anything written outside the sources root must be the fixture itself
        # or the database created by the fixture above.
        assert "fixture" in path.parts or "aes.sqlite3" in path.name, (
            f"file written outside sources root: {path}"
        )
