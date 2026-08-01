"""Atomic file writes and multi-file transactions with rollback."""

from __future__ import annotations

import os
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import BinaryIO, TextIO

from aes_core.errors import ErrorCode, FileTransactionError


def _fsync_directory(directory: Path) -> None:
    """Best-effort directory fsync (POSIX). Windows may reject opening directories."""
    try:
        fd = os.open(str(directory), os.O_RDONLY)
    except OSError:
        return
    try:
        os.fsync(fd)
    except OSError:
        pass
    finally:
        os.close(fd)


class AtomicFileWriter:
    """Write a file atomically: same-directory temp file, fsync, atomic replace.

    Usage:
        with AtomicFileWriter(target, encoding="utf-8") as writer:
            writer.write(data)
    On success the temp file replaces the target; on exception the temp file is
    removed and the original target is left untouched.
    """

    def __init__(
        self,
        target: str | Path,
        *,
        mode: str = "w",
        encoding: str = "utf-8",
        fsync: bool = True,
    ) -> None:
        self.target = Path(target)
        self.mode = mode
        self.encoding = encoding
        self.fsync = fsync
        self._temp: Path | None = None
        self._handle: TextIO | BinaryIO | None = None

    def _open_temp(self) -> TextIO | BinaryIO:
        self.target.parent.mkdir(parents=True, exist_ok=True)
        fd, temp_name = tempfile.mkstemp(
            prefix=f".{self.target.name}.",
            suffix=".tmp",
            dir=str(self.target.parent),
        )
        os.close(fd)
        self._temp = Path(temp_name)
        if "b" in self.mode:
            return self._temp.open(self.mode)
        return self._temp.open(self.mode, encoding=self.encoding)

    def __enter__(self) -> "AtomicFileWriter":
        self._handle = self._open_temp()
        return self

    def write(self, data: str | bytes) -> int:
        assert self._handle is not None
        return self._handle.write(data)  # type: ignore[arg-type]

    def commit(self) -> None:
        if self._handle is None or self._temp is None:
            raise FileTransactionError(ErrorCode.FILE_WRITE_FAILED, "no active write")
        self._handle.flush()
        if self.fsync:
            os.fsync(self._handle.fileno())
        self._handle.close()
        self._handle = None
        os.replace(self._temp, self.target)
        _fsync_directory(self.target.parent)
        self._temp = None

    def abort(self) -> None:
        if self._handle is not None:
            try:
                self._handle.close()
            except OSError:
                pass
            self._handle = None
        if self._temp is not None:
            try:
                self._temp.unlink(missing_ok=True)
            except OSError:
                pass
            self._temp = None

    def __exit__(self, exc_type: object, exc: object, tb: object) -> None:
        if exc_type is None:
            self.commit()
        else:
            self.abort()


def atomic_write_bytes(target: str | Path, data: bytes) -> None:
    with AtomicFileWriter(target, mode="wb") as writer:
        writer.write(data)


@dataclass
class _TransactionEntry:
    target: Path
    temp: Path
    original_backup: Path | None = None
    replaced: bool = False
    moved_to_backup: bool = False


class FileTransaction:
    """Stage multiple file writes and commit them with rollback on failure.

    commit_all(): for each entry, the original file is first copied to a backup
    temp; then the staged temp atomically replaces the target. If any replace
    fails, already-replaced originals are restored from their backups.
    """

    def __init__(self) -> None:
        self._entries: list[_TransactionEntry] = []
        self._committed = False

    def stage_bytes(self, target: str | Path, data: bytes) -> None:
        target_path = Path(target)
        target_path.parent.mkdir(parents=True, exist_ok=True)
        fd, temp_name = tempfile.mkstemp(
            prefix=f".{target_path.name}.",
            suffix=".stage",
            dir=str(target_path.parent),
        )
        with os.fdopen(fd, "wb") as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        self._entries.append(_TransactionEntry(target=target_path, temp=Path(temp_name)))

    def commit_all(self) -> None:
        if self._committed:
            return
        for entry in self._entries:
            try:
                if entry.target.exists():
                    backup_fd, backup_name = tempfile.mkstemp(
                        prefix=f".{entry.target.name}.",
                        suffix=".orig",
                        dir=str(entry.target.parent),
                    )
                    os.close(backup_fd)
                    entry.original_backup = Path(backup_name)
                    os.replace(entry.target, entry.original_backup)
                    entry.moved_to_backup = True
                os.replace(entry.temp, entry.target)
                entry.replaced = True
            except OSError as exc:
                self.rollback()
                raise FileTransactionError(
                    ErrorCode.FILE_WRITE_FAILED,
                    f"failed to commit transaction at {entry.target}: {exc}",
                    details={"target": str(entry.target)},
                    cause=exc,
                ) from exc
        self._committed = True
        for entry in self._entries:
            if entry.original_backup is not None:
                try:
                    entry.original_backup.unlink(missing_ok=True)
                except OSError:
                    pass

    def rollback(self) -> None:
        if self._committed:
            return
        failures: list[str] = []
        for entry in self._entries:
            # Restore only when the original was actually moved into the backup.
            # A failure can occur after that move but before the staged file
            # replaced the target; the original data then exists only in the
            # backup. An untouched empty placeholder must never overwrite the
            # still-intact target.
            if entry.moved_to_backup and entry.original_backup is not None and entry.original_backup.exists():
                try:
                    os.replace(entry.original_backup, entry.target)
                    entry.replaced = False
                    entry.moved_to_backup = False
                except OSError as exc:
                    failures.append(f"{entry.target}: {exc}")
            elif entry.replaced and entry.original_backup is None:
                # The file did not exist before the transaction and was created
                # by it; rolling back must remove it.
                try:
                    entry.target.unlink(missing_ok=True)
                    entry.replaced = False
                except OSError as exc:
                    failures.append(f"{entry.target}: {exc}")
            if entry.temp.exists():
                try:
                    entry.temp.unlink(missing_ok=True)
                except OSError:
                    pass
            if entry.original_backup is not None and entry.original_backup.exists():
                try:
                    entry.original_backup.unlink(missing_ok=True)
                except OSError:
                    pass
        if failures:
            raise FileTransactionError(
                ErrorCode.FILE_ROLLBACK_FAILED,
                "rollback partially failed; backups are preserved for manual recovery",
                details={"failures": failures},
            )
