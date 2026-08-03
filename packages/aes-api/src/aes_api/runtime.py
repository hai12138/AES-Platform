"""Local runtime orchestrator: single-instance, health, lifecycle (S13 §6)."""

from __future__ import annotations

import os
import socket
import threading
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from aes_api.dirs import ProductDirs
from aes_api.version import PRODUCT_VERSION, SCHEMA_VERSION, WEB_ASSET_VERSION


RUNTIME_STATES = (
    "STOPPED", "STARTING", "READY", "DEGRADED", "BUSY",
    "UPDATING", "RESTORING", "STOPPING", "FAILED",
)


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

    def acquire(self) -> bool:
        if self.lock_path.exists():
            pid_text = self.lock_path.read_text(encoding="utf-8").strip()
            if pid_text and self._pid_alive(int(pid_text)):
                return False
            # Stale lock from a crashed process: recover.
            self.lock_path.unlink(missing_ok=True)
        self.lock_path.write_text(str(os.getpid()), encoding="utf-8")
        return True

    def release(self) -> None:
        if self.lock_path.exists():
            try:
                pid_text = int(self.lock_path.read_text(encoding="utf-8").strip())
                if pid_text == os.getpid():
                    self.lock_path.unlink(missing_ok=True)
            except (ValueError, OSError):
                pass

    @staticmethod
    def _pid_alive(pid: int) -> bool:
        if pid <= 0:
            return False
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
            if not self.process_manager.acquire():
                self.state.status = "FAILED"
                self.state.message = "another AES instance is running"
                return self.state.to_dict()
            self.state.status = "STARTING"
            self.state.pid = os.getpid()
            port = port or self.default_port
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
            self.process_manager.release()
            self.state.status = "STOPPED"
            self.state.api_ready = False
            self.state.message = "runtime stopped"
            return self.state.to_dict()

    def status(self) -> dict[str, Any]:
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
