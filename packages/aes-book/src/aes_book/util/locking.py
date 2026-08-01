"""Cross-platform advisory file lock for per-source sync serialization."""

from __future__ import annotations

import os
import threading
from pathlib import Path

from aes_book.errors import SyncError
from aes_core.errors import ErrorCode


class FileLock:
    """Blocking cross-platform file lock (msvcrt on Windows, fcntl on POSIX)."""

    def __init__(self, path: Path, timeout: float = 120.0) -> None:
        self.path = path
        self.timeout = timeout
        self._handle = None
        self._thread_lock = threading.RLock()
        self._acquired = False

    def acquire(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._thread_lock:
            if self._acquired:
                return
            handle = self.path.open("a+", encoding="utf-8")
            try:
                self._lock_os(handle)
            except Exception:
                handle.close()
                raise
            self._handle = handle
            self._acquired = True

    def _lock_os(self, handle) -> None:  # noqa: ANN001
        if os.name == "nt":
            import msvcrt

            deadline = _monotonic() + self.timeout
            while True:
                try:
                    handle.seek(0)
                    msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
                    return
                except OSError:
                    if _monotonic() >= deadline:
                        raise SyncError(
                            ErrorCode.SYNC_FAILED,
                            f"timed out waiting for source lock {self.path}",
                        )
                    import time

                    time.sleep(0.05)
        else:
            import fcntl

            deadline = _monotonic() + self.timeout
            while True:
                try:
                    fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
                    return
                except OSError:
                    if _monotonic() >= deadline:
                        raise SyncError(
                            ErrorCode.SYNC_FAILED,
                            f"timed out waiting for source lock {self.path}",
                        )
                    import time

                    time.sleep(0.05)

    def release(self) -> None:
        with self._thread_lock:
            if not self._acquired:
                return
            try:
                if os.name == "nt":
                    import msvcrt

                    self._handle.seek(0)
                    msvcrt.locking(self._handle.fileno(), msvcrt.LK_UNLCK, 1)
                else:
                    import fcntl

                    fcntl.flock(self._handle.fileno(), fcntl.LOCK_UN)
            finally:
                self._handle.close()
                self._handle = None
                self._acquired = False

    def __enter__(self) -> "FileLock":
        self.acquire()
        return self

    def __exit__(self, *exc: object) -> None:
        self.release()


def _monotonic() -> float:
    import time

    return time.monotonic()
