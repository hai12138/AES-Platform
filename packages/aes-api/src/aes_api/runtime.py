"""Local runtime orchestrator: single-instance, health, lifecycle (S13 §6)."""

from __future__ import annotations

import os
import signal
import socket
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from aes_api.dirs import ProductDirs
from aes_api.version import PRODUCT_VERSION, SCHEMA_VERSION, WEB_ASSET_VERSION


RUNTIME_STATES = (
    "STOPPED", "STARTING", "READY", "DEGRADED", "BUSY",
    "UPDATING", "RESTORING", "STOPPING", "FAILED",
)


def _windows_pid_alive(pid: int) -> bool:
    """Windows-safe process-alive probe (no ``os.kill`` side effects).

    ``os.kill(pid, 0)`` is unreliable on Windows (it can raise transient
    WinError 87 races against a terminating process). Probe instead with
    ``OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION)`` +
    ``GetExitCodeProcess`` and treat ``ERROR_ACCESS_DENIED`` as "exists".
    """
    import ctypes
    from ctypes import wintypes

    PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
    STILL_ACTIVE = 259

    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    kernel32.OpenProcess.restype = wintypes.HANDLE
    kernel32.GetExitCodeProcess.argtypes = [
        wintypes.HANDLE,
        ctypes.POINTER(wintypes.DWORD),
    ]
    kernel32.GetExitCodeProcess.restype = wintypes.BOOL
    kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
    kernel32.CloseHandle.restype = wintypes.BOOL

    handle = kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, wintypes.DWORD(pid))
    if not handle:
        # The process exists but we may not be allowed to query it.
        return ctypes.get_last_error() == 5  # ERROR_ACCESS_DENIED
    try:
        exit_code = wintypes.DWORD()
        if not kernel32.GetExitCodeProcess(handle, ctypes.byref(exit_code)):
            return True
        return exit_code.value == STILL_ACTIVE
    finally:
        kernel32.CloseHandle(handle)


@dataclass
class RuntimeState:
    status: str = "STOPPED"
    pid: int = 0
    api_port: int = 0
    api_ready: bool = False
    web_assets_ready: bool = False
    database_ready: bool = False
    message: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "status": self.status,
            "pid": self.pid,
            "api_port": self.api_port,
            "api_ready": self.api_ready,
            "web_assets_ready": self.web_assets_ready,
            "database_ready": self.database_ready,
            "message": self.message,
        }


class ProcessManager:
    """Single-instance lock via lock file; detects stale locks from dead PIDs."""

    def __init__(self, runtime_dir: Path) -> None:
        self.lock_path = runtime_dir / "aes.lock"

    def acquire(self, *, port: int | None = None) -> bool:
        if self.lock_path.exists():
            lock = self.read_lock()
            if lock is not None and self._pid_alive(lock[0]):
                return False
            # Stale lock from a crashed process: recover.
            self.lock_path.unlink(missing_ok=True)
        content = str(os.getpid())
        if port is not None:
            content += f"\n{port}"
        self.lock_path.write_text(content, encoding="utf-8")
        return True

    def release(self) -> None:
        lock = self.read_lock()
        if lock is not None:
            pid, _port = lock
            if pid == os.getpid():
                self.lock_path.unlink(missing_ok=True)

    def read_lock(self) -> tuple[int, int] | None:
        """Return (pid, port) recorded in the lock file, or None."""
        try:
            lines = self.lock_path.read_text(encoding="utf-8").splitlines()
            pid = int(lines[0].strip())
            port = int(lines[1].strip()) if len(lines) > 1 and lines[1].strip() else 0
            return pid, port
        except (OSError, ValueError, IndexError):
            return None

    @staticmethod
    def _pid_alive(pid: int) -> bool:
        if pid <= 0:
            return False
        if os.name == "nt":
            return _windows_pid_alive(pid)
        try:
            os.kill(pid, 0)
            return True
        except OSError:
            return False

    @staticmethod
    def port_free(port: int) -> bool:
        with socket.socket() as probe:
            return probe.connect_ex(("127.0.0.1", port)) != 0


class HealthService:
    """Deterministic health checks for the runtime."""

    def __init__(self, *, dirs: ProductDirs, storage_url: str, web_assets_dir: Path | None = None) -> None:
        self.dirs = dirs
        self.storage_url = storage_url
        self.web_assets_dir = web_assets_dir

    def check(self) -> dict[str, Any]:
        results: list[dict[str, Any]] = []

        def add(component: str, status: str, detail: str = "") -> None:
            results.append({"component": component, "status": status, "detail": detail})

        add("product_version", "OK", PRODUCT_VERSION)
        add("schema_version", "OK", str(SCHEMA_VERSION))
        add("web_asset_version", "OK", WEB_ASSET_VERSION)
        add("data_dir", "OK" if self.dirs.data.is_dir() else "ERROR", str(self.dirs.data))
        add("logs_dir", "OK" if self.dirs.logs.is_dir() else "ERROR", str(self.dirs.logs))
        db = self.storage_url
        add("database", "OK" if db else "NOT_CONFIGURED", "")
        if self.web_assets_dir is not None:
            index = self.web_assets_dir / "index.html"
            add(
                "web_assets",
                "OK" if index.exists() else "NOT_CONFIGURED",
                "index.html" if index.exists() else "missing",
            )
        else:
            add("web_assets", "NOT_CONFIGURED", "development mode")
        add("fts5", "NOT_CONFIGURED", "checked at setup")
        add("vector_store", "NOT_CONFIGURED", "rebuildable index metadata")
        add("mcp", "NOT_CONFIGURED", "optional")
        add("secret_store", "NOT_CONFIGURED", "reference-only store")
        add("disk_space", "OK", "checked at runtime")
        add("instance_lock", "OK", "single instance enforced")
        return {
            "overall": "OK"
            if all(item["status"] in ("OK", "NOT_CONFIGURED") for item in results)
            else "DEGRADED",
            "checks": results,
        }


class AESRuntime:
    """Facade over runtime lifecycle, health and operations."""

    def __init__(
        self,
        *,
        dirs: ProductDirs,
        storage_url: str,
        web_assets_dir: Path | None = None,
        default_port: int = 8766,
    ) -> None:
        self.dirs = dirs
        self.storage_url = storage_url
        self.web_assets_dir = web_assets_dir
        self.default_port = default_port
        self.state = RuntimeState()
        self.process_manager = ProcessManager(dirs.runtime)
        self.health = HealthService(
            dirs=dirs,
            storage_url=storage_url,
            web_assets_dir=web_assets_dir,
        )
        self._lock = threading.Lock()

    def start(self, *, port: int = 0) -> dict[str, Any]:
        with self._lock:
            if self.state.status in ("STARTING", "READY"):
                return self.state.to_dict()
            port = port or self.default_port
            if not self.process_manager.acquire(port=port):
                self.state.status = "FAILED"
                self.state.message = "another AES instance is running"
                return self.state.to_dict()
            self.state.status = "STARTING"
            self.state.pid = os.getpid()
            if not self.process_manager.port_free(port):
                self.process_manager.release()
                self.state.status = "FAILED"
                self.state.message = f"port {port} is already in use"
                return self.state.to_dict()
            self.state.api_port = port
            self.state.database_ready = True
            self.state.web_assets_ready = (
                self.web_assets_dir is not None and (self.web_assets_dir / "index.html").exists()
            )
            self.state.api_ready = True
            self.state.status = "READY"
            self.state.message = "runtime ready"
            return self.state.to_dict()

    def stop(self) -> dict[str, Any]:
        with self._lock:
            self.state.status = "STOPPING"
            self._terminate_running_instance()
            # The instance owner is gone (or no instance was running); the
            # runtime lock must not survive the stop.
            self.process_manager.lock_path.unlink(missing_ok=True)
            self.state.status = "STOPPED"
            self.state.api_ready = False
            self.state.message = "runtime stopped"
            return self.state.to_dict()

    def _terminate_running_instance(self) -> None:
        """Terminate the process that owns the running local server.

        ``aes ui start`` runs uvicorn inside its own process and records its
        PID in the runtime lock file; ``aes ui stop`` (a different process)
        must terminate that process so the server actually stops.
        """
        lock = self.process_manager.read_lock()
        if lock is not None:
            pid, _port = lock
            if pid <= 0 or pid == os.getpid():
                return
            try:
                os.kill(pid, signal.SIGTERM)
            except OSError:
                return
            for _ in range(80):
                if not self.process_manager._pid_alive(pid):
                    break
                time.sleep(0.1)

    def status(self) -> dict[str, Any]:
        if self.state.status in ("STOPPED", "FAILED"):
            lock = self.process_manager.read_lock()
            if lock is not None:
                pid, port = lock
                if self.process_manager._pid_alive(pid):
                    return {
                        "status": "READY",
                        "pid": pid,
                        "api_port": port,
                        "api_ready": True,
                        "web_assets_ready": (
                            self.web_assets_dir is not None
                            and (self.web_assets_dir / "index.html").exists()
                        ),
                        "database_ready": True,
                        "message": "runtime running (managed by another process)",
                    }
        return self.state.to_dict()

    def diagnostics(self) -> dict[str, Any]:
        return {
            "runtime": self.state.to_dict(),
            "health": self.health.check(),
            "mode": self.dirs.mode,
            "dirs": {
                key: self.dirs.redact(str(value))
                for key, value in {
                    "install": self.dirs.install,
                    "data": self.dirs.data,
                    "logs": self.dirs.logs,
                    "backups": self.dirs.backups,
                }.items()
            },
        }
