"""Cross-platform source mirror semantics."""

from __future__ import annotations

import tempfile
from pathlib import Path

from aes_book.mirror.scan import content_hash
from aes_book.model import FileManifestEntry, FileType
from aes_book.util.git import validate_git_url
from aes_book.util.locking import FileLock


def _entry(rel: str, sha: str) -> FileManifestEntry:
    return FileManifestEntry(
        rel_path=rel,
        size=1,
        sha256=sha,
        file_type=FileType.MARKDOWN,
        is_canonical=True,
        is_translation=False,
    )


def test_absolute_local_paths_normalize_to_forward_slashes() -> None:
    with tempfile.TemporaryDirectory() as raw:
        value = validate_git_url(str(Path(raw)))
        assert "\\" not in value


def test_content_hash_is_deterministic_regardless_of_order() -> None:
    unordered = [_entry("b.md", "1" * 64), _entry("a.md", "2" * 64)]
    sorted_entries = [_entry("a.md", "2" * 64), _entry("b.md", "1" * 64)]
    assert content_hash(unordered) == content_hash(sorted_entries)


def test_file_lock_acquire_release_cross_platform(tmp_path: Path) -> None:
    lock_path = tmp_path / ".locks" / "ai-agent-book.lock"
    first = FileLock(lock_path, timeout=10)
    second = FileLock(lock_path, timeout=10)
    with first:
        assert lock_path.exists()
    with second:
        pass
    with first:
        pass
