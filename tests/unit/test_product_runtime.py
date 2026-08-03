"""S13 unit tests: runtime states, instance lock, operations, dirs, secrets."""

from __future__ import annotations

import os
import time
from pathlib import Path

import pytest

from aes_api.dirs import resolve_dirs
from aes_api.operations import OperationManager
from aes_api.runtime import AESRuntime, ProcessManager
from aes_api.secrets import SecretRedactor, SecretStore


def test_runtime_lifecycle(tmp_path: Path) -> None:
    dirs = resolve_dirs(install_root=tmp_path / "install")
    dirs.ensure()
    runtime = AESRuntime(
        dirs=dirs,
        storage_url="sqlite:///none.db",
        default_port=8766,
    )
    assert runtime.status()["status"] == "STOPPED"
    started = runtime.start(port=0)
    assert started["status"] == "READY"
    assert started["api_ready"] is True
    runtime.stop()
    assert runtime.status()["status"] == "STOPPED"


def test_single_instance_lock(tmp_path: Path) -> None:
    manager = ProcessManager(tmp_path / "runtime")
    manager.lock_path.parent.mkdir(parents=True)
    assert manager.acquire() is True
    assert manager.acquire() is False  # second instance blocked
    manager.release()
    assert manager.acquire() is True
    manager.release()


def test_lock_records_pid_and_port(tmp_path: Path) -> None:
    manager = ProcessManager(tmp_path / "runtime")
    manager.lock_path.parent.mkdir(parents=True)
    assert manager.acquire(port=8793) is True
    pid, port = manager.read_lock()
    assert pid == os.getpid()
    assert port == 8793
    manager.release()
    assert manager.read_lock() is None


def test_status_and_stop_reflect_other_process_instance(tmp_path: Path) -> None:
    dirs = resolve_dirs(install_root=tmp_path / "install")
    dirs.ensure()
    starter = AESRuntime(dirs=dirs, storage_url="sqlite:///none.db", default_port=8794)
    assert starter.start(port=8794)["status"] == "READY"
    # A second runtime instance (simulating `aes ui status` from another
    # process) must observe the running instance and be able to stop it.
    observer = AESRuntime(dirs=dirs, storage_url="sqlite:///none.db", default_port=8794)
    observed = observer.status()
    assert observed["status"] == "READY"
    assert observed["pid"] == os.getpid()
    assert observed["api_port"] == 8794
    stopped = observer.stop()
    assert stopped["status"] == "STOPPED"
    time.sleep(0.2)
    assert not (dirs.runtime / "aes.lock").exists()


def test_stale_lock_recovery(tmp_path: Path) -> None:
    manager = ProcessManager(tmp_path / "runtime")
    manager.lock_path.parent.mkdir(parents=True)
    manager.lock_path.write_text("999999999", encoding="utf-8")  # dead pid
    assert manager.acquire() is True
    manager.release()


def test_operation_lifecycle() -> None:
    manager = OperationManager()
    op = manager.create(operation_type="backup", cancellable=True, idempotency_key="k1")
    assert op["status"] == "PLANNED"
    assert manager.create(operation_type="backup", idempotency_key="k1")["operation_id"] == op["operation_id"]
    manager.transition(op["operation_id"], "RUNNING", progress=0.5, step="snapshot")
    running = manager.get(op["operation_id"])
    assert running["status"] == "RUNNING" and running["progress"] == 0.5
    manager.transition(op["operation_id"], "COMPLETED", progress=1.0)
    assert manager.get(op["operation_id"])["completed_at"]
    with pytest.raises(ValueError):
        manager.transition(op["operation_id"], "BOGUS")


def test_operation_cancel_requires_flag() -> None:
    manager = OperationManager()
    op = manager.create(operation_type="x", cancellable=False)
    with pytest.raises(ValueError):
        manager.cancel(op["operation_id"])
    op2 = manager.create(operation_type="x", cancellable=True)
    cancelled = manager.cancel(op2["operation_id"])
    assert cancelled["status"] == "CANCELLING"


def test_dirs_policy_and_redaction(tmp_path: Path) -> None:
    dirs = resolve_dirs(install_root=tmp_path / "install")
    dirs.ensure()
    assert dirs.cache.is_dir()
    assert dirs.backups.is_dir()
    redacted = dirs.redact(str(tmp_path))
    assert "[PATH]" in redacted


def test_secret_store_reference_only() -> None:
    store = SecretStore(session_secrets={"key": "secret-value"})
    reference = store.create_reference(key="key", backend="session")
    assert "secret-value" not in str(store.references())
    assert store.resolve(reference) == "secret-value"
    store.rotate(reference, value="new-value")
    assert store.resolve(reference) == "new-value"
    store.delete(reference)
    assert store.references() == []


def test_secret_redactor_hides_values() -> None:
    redactor = SecretRedactor()
    redacted = redactor.redact({"token": "sk-abcdefghijklmnopqrstuvwxyz123456"})
    assert "sk-abcdefghijklmnopqrstuvwxyz123456" not in str(redacted)
    assert "[REDACTED]" in str(redacted)
