"""Unit tests for atomic file writes and transactions."""

from __future__ import annotations

from pathlib import Path

import pytest
import os

from aes_core.errors import ErrorCode, FileTransactionError
from aes_core.fs.atomic import AtomicFileWriter, FileTransaction, atomic_write_bytes


def test_atomic_writer_commit(tmp_path: Path) -> None:
    target = tmp_path / "file.txt"
    with AtomicFileWriter(target, encoding="utf-8") as writer:
        writer.write("new content")
    assert target.read_text(encoding="utf-8") == "new content"
    assert list(tmp_path.glob("*.tmp")) == []


def test_atomic_writer_abort_preserves_original(tmp_path: Path) -> None:
    target = tmp_path / "file.txt"
    target.write_text("original", encoding="utf-8")
    with pytest.raises(RuntimeError):
        with AtomicFileWriter(target, encoding="utf-8") as writer:
            writer.write("replacement")
            raise RuntimeError("abort")
    assert target.read_text(encoding="utf-8") == "original"
    assert list(tmp_path.glob("*.tmp")) == []


def test_atomic_write_bytes(tmp_path: Path) -> None:
    target = tmp_path / "data.bin"
    atomic_write_bytes(target, b"\x00\x01")
    assert target.read_bytes() == b"\x00\x01"


def test_file_transaction_commit(tmp_path: Path) -> None:
    first = tmp_path / "a.txt"
    second = tmp_path / "b.txt"
    first.write_text("old-a", encoding="utf-8")
    transaction = FileTransaction()
    transaction.stage_bytes(first, b"new-a")
    transaction.stage_bytes(second, b"new-b")
    transaction.commit_all()
    assert first.read_text(encoding="utf-8") == "new-a"
    assert second.read_text(encoding="utf-8") == "new-b"


def test_file_transaction_rollback_on_failure(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    first = tmp_path / "a.txt"
    second = tmp_path / "b.txt"
    first.write_text("old-a", encoding="utf-8")
    second.write_text("old-b", encoding="utf-8")
    transaction = FileTransaction()
    transaction.stage_bytes(first, b"new-a")
    transaction.stage_bytes(second, b"should-fail")

    real_replace = os.replace
    calls: list[tuple[object, object]] = []

    def flaky(src: object, dst: object) -> None:
        calls.append((src, dst))
        if len(calls) == 3:  # entry2 commit fails after entry1 already replaced
            raise OSError("simulated commit failure")
        real_replace(src, dst)

    monkeypatch.setattr(os, "replace", flaky)
    with pytest.raises(FileTransactionError) as exc_info:
        transaction.commit_all()
    assert exc_info.value.code is ErrorCode.FILE_WRITE_FAILED
    assert first.read_text(encoding="utf-8") == "old-a", "already-replaced file must be restored"
    assert second.read_text(encoding="utf-8") == "old-b"
    assert not list(tmp_path.glob("*.stage"))


def test_file_transaction_rollback_restores_original_when_replace_fails_after_move(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Regression: a failure after target->backup move but before temp->target
    replace must still restore the original file (it exists only in the backup)."""
    first = tmp_path / "a.txt"
    second = tmp_path / "b.txt"
    first.write_text("old-a", encoding="utf-8")
    second.write_text("old-b", encoding="utf-8")
    transaction = FileTransaction()
    transaction.stage_bytes(first, b"new-a")
    transaction.stage_bytes(second, b"should-fail")

    real_replace = os.replace
    calls: list[tuple[object, object]] = []

    def flaky(src: object, dst: object) -> None:
        calls.append((src, dst))
        # Call 4 = entry2's temp->target replace, after entry2's original was
        # already moved to its backup.
        if len(calls) == 4:
            raise OSError("simulated replace failure after original moved")
        real_replace(src, dst)

    monkeypatch.setattr(os, "replace", flaky)
    with pytest.raises(FileTransactionError) as exc_info:
        transaction.commit_all()
    assert exc_info.value.code is ErrorCode.FILE_WRITE_FAILED
    assert first.read_text(encoding="utf-8") == "old-a"
    assert second.read_text(encoding="utf-8") == "old-b", "original must be restored from backup"
    assert not list(tmp_path.glob("*.stage"))
    assert not list(tmp_path.glob("*.orig"))


def test_file_transaction_rollback_removes_newly_created_files(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A file that did not exist before the transaction must not survive rollback."""
    existing = tmp_path / "existing.txt"
    created = tmp_path / "created.txt"
    failing = tmp_path / "failing.txt"
    existing.write_text("old", encoding="utf-8")
    failing.write_text("old-failing", encoding="utf-8")
    assert not created.exists()

    transaction = FileTransaction()
    transaction.stage_bytes(existing, b"new-existing")
    transaction.stage_bytes(created, b"new-created")
    transaction.stage_bytes(failing, b"should-fail")

    real_replace = os.replace
    calls: list[tuple[object, object]] = []

    def flaky(src: object, dst: object) -> None:
        calls.append((src, dst))
        # Call 5 = failing.txt's temp->target replace, after existing.txt and
        # created.txt (a brand-new file) were both committed.
        if len(calls) == 5:
            raise OSError("simulated failure after new file created")
        real_replace(src, dst)

    monkeypatch.setattr(os, "replace", flaky)
    with pytest.raises(FileTransactionError):
        transaction.commit_all()
    assert existing.read_text(encoding="utf-8") == "old"
    assert not created.exists(), "newly created file must be removed on rollback"
    assert failing.read_text(encoding="utf-8") == "old-failing"
    assert not list(tmp_path.glob("*.stage"))


def test_rollback_after_successful_commit_is_noop(tmp_path: Path) -> None:
    """Rollback must never undo a fully committed transaction."""
    target = tmp_path / "committed.txt"
    transaction = FileTransaction()
    transaction.stage_bytes(target, b"committed")
    transaction.commit_all()
    transaction.rollback()
    assert target.read_text(encoding="utf-8") == "committed"
