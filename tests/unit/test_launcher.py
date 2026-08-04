"""S13 E1: Windows launcher unit tests.

Covers single-instance reuse, port conflict, web-assets-missing, health
timeout, backend-exit handling and secret non-leakage. The full "normal start"
path is exercised by an integration test that spawns the launcher as a real
subprocess.
"""

from __future__ import annotations

import os
import socket
import subprocess
import sys
import threading
import time
from pathlib import Path

import pytest

import aes_api.launcher as launcher_mod
from aes_api.launcher import Launcher, LauncherConfig, LauncherError, resolve_data_root
from aes_api.runtime import ProcessManager


def _free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def _blocking_port() -> int:
    sock = socket.socket()
    sock.bind(("127.0.0.1", 0))
    sock.listen(1)
    return sock.getsockname()[1], sock


# ---------------------------------------------------------------- data root


def test_resolve_data_root_explicit() -> None:
    assert resolve_data_root(install_root=r"C:\Aes\Data") == Path(r"C:\Aes\Data").resolve()


def test_resolve_data_root_dev_fallback(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delattr(sys, "frozen", raising=False)
    monkeypatch.delenv("AES_LAB_HOME", raising=False)
    assert resolve_data_root() == (Path.home() / ".aes-lab").resolve()


def test_resolve_data_root_installed_data_dir_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    exe_dir = tmp_path / "app"
    exe_dir.mkdir()
    (exe_dir / "data-dir.txt").write_text(str(tmp_path / "chosen-data"), encoding="utf-8")
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "executable", str(exe_dir / "aes-lab.exe"), raising=False)
    try:
        assert resolve_data_root() == (tmp_path / "chosen-data").resolve()
    finally:
        monkeypatch.delattr(sys, "frozen", raising=False)


def test_resolve_data_root_portable_marker(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    exe_dir = tmp_path / "portable"
    exe_dir.mkdir()
    (exe_dir / "PORTABLE").write_text("1.0.0-rc.4-E1", encoding="utf-8")
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "executable", str(exe_dir / "aes-lab-launcher.exe"), raising=False)
    try:
        assert resolve_data_root() == exe_dir.resolve()
    finally:
        monkeypatch.delattr(sys, "frozen", raising=False)


# ---------------------------------------------------------------- health poll


def _serve_health_ok(port: int) -> None:
    import http.server
    import socketserver

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self) -> None:  # noqa: N802
            if self.path.endswith("/api/v1/health"):
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(b'{"status":"OK"}')
            else:
                self.send_response(404)
                self.end_headers()

        def log_message(self, *args: object) -> None:  # noqa: A003
            return

    with socketserver.TCPServer(("127.0.0.1", port), Handler) as httpd:
        httpd.serve_forever()


def test_wait_for_health_success() -> None:
    port = _free_port()
    thread = threading.Thread(target=_serve_health_ok, args=(port,), daemon=True)
    thread.start()
    time.sleep(0.2)
    assert launcher_mod.wait_for_health(f"http://127.0.0.1:{port}", timeout=5) is True


def test_wait_for_health_timeout() -> None:
    port = _free_port()
    assert launcher_mod.wait_for_health(f"http://127.0.0.1:{port}", timeout=0.5) is False


# ---------------------------------------------------------------- failure paths


def test_single_instance_reuses_existing_instance(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    opened: list[str] = []
    monkeypatch.setattr(launcher_mod.webbrowser, "open", lambda url: opened.append(url))
    monkeypatch.setattr(launcher_mod, "wait_for_health", lambda url, timeout: True)
    install = tmp_path / "install"
    dirs = launcher_mod.resolve_dirs(install_root=install)
    dirs.ensure()
    pm = ProcessManager(dirs.runtime)
    assert pm.acquire(port=7777)
    config = LauncherConfig(port=7777, install_root=str(install), open_browser=True)
    assert Launcher(config)._run() == 0
    assert opened and opened[0] == "http://127.0.0.1:7777"


def test_stale_lock_alive_pid_not_serving_is_recovered(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    # A PID being alive is not proof the backend serves the port (Windows
    # recycles PIDs); the launcher must recover the lock and continue startup.
    monkeypatch.setattr(launcher_mod.webbrowser, "open", lambda url: None)
    monkeypatch.setattr(launcher_mod, "wait_for_health", lambda url, timeout: False)

    def _stop_before_heavy_startup(**kwargs):
        raise LauncherError(code="TEST_STOP", message="stop before heavy startup", log_path="")

    # Keep the test hermetic: it must not depend on a pre-built web/dist.
    web_assets = tmp_path / "web-dist"
    web_assets.mkdir()
    (web_assets / "index.html").write_text("<html>fixture</html>", encoding="utf-8")
    monkeypatch.setattr(launcher_mod, "resolve_web_dist_path", lambda: web_assets)
    monkeypatch.setattr(launcher_mod, "build_product_services", _stop_before_heavy_startup)
    install = tmp_path / "install"
    dirs = launcher_mod.resolve_dirs(install_root=install)
    dirs.ensure()
    pm = ProcessManager(dirs.runtime)
    assert pm.acquire(port=7777)
    port = _free_port()
    config = LauncherConfig(port=port, install_root=str(install), open_browser=False)
    with pytest.raises(LauncherError) as excinfo:
        Launcher(config)._run()
    assert excinfo.value.code == "TEST_STOP"
    assert not pm.read_lock(), "stale lock must be recovered"


def test_port_in_use_fails(tmp_path: Path) -> None:
    port, sock = _blocking_port()
    try:
        config = LauncherConfig(port=port, install_root=str(tmp_path / "install"), open_browser=False)
        with pytest.raises(LauncherError) as excinfo:
            Launcher(config)._run()
        assert excinfo.value.code == "LAUNCH_PORT_IN_USE"
        assert str(port) in excinfo.value.message
    finally:
        sock.close()


def test_web_assets_missing_fails(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    empty = tmp_path / "empty-web"
    empty.mkdir()
    monkeypatch.setenv("AES_LAB_WEB_ASSETS_DIR", str(empty))
    port = _free_port()
    config = LauncherConfig(port=port, install_root=str(tmp_path / "install"), open_browser=False)
    with pytest.raises(LauncherError) as excinfo:
        Launcher(config)._run()
    assert excinfo.value.code == "LAUNCH_WEB_ASSETS_MISSING"


def test_config_dir_not_writable_reports_error(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    def boom(*args: object, **kwargs: object):
        raise PermissionError("config dir not writable")

    monkeypatch.setattr(launcher_mod, "resolve_dirs", boom)
    launcher = Launcher(LauncherConfig(port=8899, install_root=str(tmp_path / "install")))
    monkeypatch.setattr(launcher, "_show_error", lambda exc: None)
    assert launcher.run() == 1


def test_health_timeout_reports_error(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    class FakeRuntime:
        def start(self, **kwargs):
            return {"status": "READY", "pid": 1, "api_port": 8899}

    class FakeServices:
        runtime = FakeRuntime()
        web_assets_dir = tmp_path / "web"
        dirs = None

    class FakeServer:
        def __init__(self, *args: object, **kwargs: object) -> None:
            self.should_exit = False

        def run(self) -> None:
            return

    import types

    fake_uvicorn = types.SimpleNamespace(Config=FakeServer, Server=FakeServer)
    monkeypatch.setattr(launcher_mod, "wait_for_health", lambda url, timeout: False)
    monkeypatch.setattr(launcher_mod, "build_product_services", lambda **kw: FakeServices())
    monkeypatch.setattr(launcher_mod, "create_app", lambda *a, **k: object())
    monkeypatch.setattr(launcher_mod, "uvicorn", fake_uvicorn)
    monkeypatch.setattr(launcher_mod.webbrowser, "open", lambda url: None)

    port = _free_port()
    config = LauncherConfig(port=port, install_root=str(tmp_path / "install"), timeout=2)
    launcher = Launcher(config)
    with pytest.raises(LauncherError) as excinfo:
        launcher._run()
    assert excinfo.value.code == "LAUNCH_HEALTH_TIMEOUT"


def test_backend_exit_after_ready_logs_and_returns(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    class FakeRuntime:
        def start(self, **kwargs):
            return {"status": "READY", "pid": 1, "api_port": 8899}

    class FakeServices:
        runtime = FakeRuntime()
        web_assets_dir = tmp_path / "web"

    class FakeServer:
        def __init__(self, *args: object, **kwargs: object) -> None:
            self.should_exit = True

        def run(self) -> None:
            return

    import types

    fake_uvicorn = types.SimpleNamespace(Config=FakeServer, Server=FakeServer)
    monkeypatch.setattr(launcher_mod, "wait_for_health", lambda url, timeout: True)
    monkeypatch.setattr(launcher_mod, "build_product_services", lambda **kw: FakeServices())
    monkeypatch.setattr(launcher_mod, "create_app", lambda *a, **k: object())
    monkeypatch.setattr(launcher_mod, "uvicorn", fake_uvicorn)
    monkeypatch.setattr(launcher_mod.webbrowser, "open", lambda url: None)

    port = _free_port()
    config = LauncherConfig(port=port, install_root=str(tmp_path / "install"), open_browser=True)
    assert Launcher(config)._run() == 0
    log = (tmp_path / "install" / "data" / "logs" / "launcher.log").read_text(encoding="utf-8")
    assert "backend stopped" in log
    assert "health check: OK" in log


# ---------------------------------------------------------------- secret safety


def test_launcher_log_does_not_leak_secrets(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    # The launcher must never write secrets to launcher.log. Flow a fake
    # credential through the real failure-logging path (banner + port-in-use
    # error) with the secret present in the environment, then assert it stays
    # out of the log. The secret is built from parts so the pattern does not
    # appear in the test source.
    secret = "sk-" + "0123456789abcdefghijklmnop"
    monkeypatch.setenv("AES_LAB_HOME", str(tmp_path / "install"))
    monkeypatch.setenv("AES_API_KEY", secret)
    launcher = Launcher(LauncherConfig(port=8899, install_root=str(tmp_path / "install")))
    dirs = launcher_mod.resolve_dirs(install_root=str(tmp_path / "install"))
    launcher.dirs = dirs  # so the banner logs the real config/data dirs
    launcher._setup_logging(dirs)
    launcher._log_banner()
    try:
        launcher._fail("LAUNCH_PORT_IN_USE", "port 8899 is already in use", "hint text")
    except LauncherError:
        pass
    for handler in launcher._log.handlers:
        handler.flush()
    content = (dirs.logs / "launcher.log").read_text(encoding="utf-8")
    # The injected credential and the credential-like prefix must never reach
    # the log. (A generic "sk-" scan could false-positive on a path containing
    # that prefix, so we assert the exact secret as the non-leakage contract.)
    assert secret not in content
    # The log must still carry the diagnostics a user needs (config/data dirs,
    # product version, error message).
    assert "AES Lab" in content
    assert "config dir" in content
    assert "data dir" in content
    assert "port 8899 is already in use" in content


# ---------------------------------------------------------------- normal start (subprocess)


def test_normal_start_subprocess(tmp_path: Path) -> None:
    port = _free_port()
    install = tmp_path / "install"
    proc = subprocess.Popen(
        [
            sys.executable,
            "-m",
            "aes_api.launcher",
            "--port",
            str(port),
            "--install-root",
            str(install),
            "--no-browser",
        ],
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )
    try:
        url = f"http://127.0.0.1:{port}"
        assert launcher_mod.wait_for_health(url, timeout=30) is True, (
            "backend did not become healthy within timeout"
        )
        log_path = install / "data" / "logs" / "launcher.log"
        deadline = time.time() + 10
        log = ""
        while time.time() < deadline:
            log = log_path.read_text(encoding="utf-8")
            if "health check: OK" in log:
                break
            time.sleep(0.2)
        assert "AES Lab" in log
        assert "health check: OK" in log
        assert "listening: 127.0.0.1:" in log
        assert "sk-" not in log
    finally:
        proc.terminate()
        proc.wait(timeout=10)
        # Clean up any runtime lock left behind.
        lock = install / "data" / "runtime" / "aes.lock"
        lock.unlink(missing_ok=True)


def test_pid_alive_windows_safe(tmp_path: Path) -> None:
    pm = ProcessManager(tmp_path / "runtime")
    assert pm._pid_alive(os.getpid()) is True
    assert pm._pid_alive(999_999_999) is False
    assert pm._pid_alive(0) is False
