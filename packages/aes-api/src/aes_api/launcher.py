"""AES Lab Windows launcher (S13 E1).

Double-click entry point that owns the local backend lifecycle:

    single instance -> config/data dirs -> logging -> port check ->
    web assets check -> start backend -> poll health -> open browser ->
    keep running until the backend exits.

On any failure the launcher never exits silently: it logs a traceback and
shows a user-visible error (Windows MessageBox, falling back to stderr).

The launcher runs the backend in-process (uvicorn inside the same frozen
runtime) so there is no orphaned child process and ``aes ui stop`` still
terminates the single instance through the runtime lock.
"""

from __future__ import annotations

import argparse
import http.client
import logging
import os
import sys
import threading
import time
import traceback
import urllib.request
import webbrowser
from dataclasses import dataclass
from pathlib import Path

import uvicorn

from aes_api.app import create_app
from aes_api.dirs import ProductDirs, resolve_dirs
from aes_api.runtime import ProcessManager
from aes_api.security import SessionStore
from aes_api.services import build_product_services
from aes_api.version import PRODUCT_VERSION
from aes_core.resources import resolve_web_dist_path

DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 8766
HEALTH_TIMEOUT_SECONDS = 60.0
HEALTH_POLL_INTERVAL = 0.25
HEALTH_REQUEST_TIMEOUT = 1.0
# Grace window used when reusing a supposedly-live instance. Must be long
# enough for a freshly double-clicked instance to finish booting (lock is
# written before uvicorn binds), otherwise a second launcher would steal the
# first instance's lock and double-launch on the same port.
REUSE_HEALTH_TIMEOUT = 8.0

LAUNCHER_LOG = "launcher.log"
BACKEND_LOG = "backend.log"

LAUNCHER_LOGGER = "aes_launcher"

# Set (any value) to suppress the modal error dialog; used by tests and
# automated runs. Errors then go to stderr (when attached).
NO_DIALOG_ENV = "AES_LAB_NO_DIALOG"

# Loopback health probe that never goes through a system HTTP proxy: a proxy
# configured for the whole machine would otherwise reject 127.0.0.1 and turn a
# healthy backend into a false LAUNCH_HEALTH_TIMEOUT.
_LOOPBACK_OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))


class LauncherError(Exception):
    """A user-facing launch failure with an actionable hint."""

    def __init__(self, *, code: str, message: str, hint: str = "", log_path: str = "") -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.hint = hint
        self.log_path = log_path


@dataclass
class LauncherConfig:
    host: str = DEFAULT_HOST
    port: int = DEFAULT_PORT
    timeout: float = HEALTH_TIMEOUT_SECONDS
    install_root: str = ""
    open_browser: bool = True


def _portable_marker() -> bool:
    """True when running from a portable bundle (PORTABLE marker file)."""
    if not getattr(sys, "frozen", False):
        return False
    exe_dir = Path(sys.executable).resolve().parent
    return any((candidate / "PORTABLE").exists() for candidate in (exe_dir, exe_dir / "_internal"))


def resolve_data_root(*, install_root: str = "") -> Path:
    """Resolve the AES Lab data root for the current deployment shape.

    Priority (mirrors the CLI's ``_default_install_root``):

    1. explicit ``--install-root`` argument;
    2. ``AES_LAB_HOME`` environment override;
    3. installed runtime: ``data-dir.txt`` written by the installer next to
       the executable;
    4. portable runtime: the directory holding the executable;
    5. development fallback: ``~/.aes-lab``.
    """
    if install_root:
        return Path(install_root).expanduser().resolve()
    override = os.environ.get("AES_LAB_HOME")
    if override:
        return Path(override).expanduser().resolve()
    if getattr(sys, "frozen", False):
        exe_dir = Path(sys.executable).resolve().parent
        data_dir_file = exe_dir / "data-dir.txt"
        if data_dir_file.exists():
            content = data_dir_file.read_text(encoding="utf-8").strip()
            if content:
                return Path(content).expanduser().resolve()
        if _portable_marker():
            return exe_dir
    return Path.home() / ".aes-lab"


def wait_for_health(url: str, timeout: float) -> bool:
    """Poll ``/api/v1/health`` until it returns 200 or ``timeout`` elapses.

    Uses a proxy-bypassing opener so corporate/system proxy settings cannot
    turn a healthy loopback backend into a false timeout.
    """
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            with _LOOPBACK_OPENER.open(
                f"{url}/api/v1/health", timeout=HEALTH_REQUEST_TIMEOUT
            ) as response:
                if response.status == 200:
                    return True
        except (OSError, http.client.HTTPException):
            # Connection refused/reset, or a malformed/non-HTTP reply on the
            # recorded port (a recycled PID's unrelated service) — all mean
            # "not serving health".
            pass
        time.sleep(HEALTH_POLL_INTERVAL)
    return False


class Launcher:
    """Owns the double-click lifecycle for the local AES Lab backend."""

    def __init__(self, config: LauncherConfig | None = None) -> None:
        self.config = config or LauncherConfig()
        self.dirs: ProductDirs | None = None
        self.log_path = ""
        self.backend_log_path = ""
        self._log: logging.Logger | None = None

    # ---- logging -----------------------------------------------------------

    def _setup_logging(self, dirs: ProductDirs) -> None:
        dirs.ensure()
        self.log_path = dirs.logs / LAUNCHER_LOG
        self.backend_log_path = dirs.logs / BACKEND_LOG

        launcher_handler = logging.FileHandler(self.log_path, encoding="utf-8")
        launcher_handler.setFormatter(
            logging.Formatter("%(asctime)s %(levelname)s %(message)s")
        )
        logger = logging.getLogger(LAUNCHER_LOGGER)
        logger.setLevel(logging.INFO)
        logger.handlers.clear()
        logger.addHandler(launcher_handler)
        logger.propagate = False
        self._log = logger

        # Backend (uvicorn + product) logs go to backend.log. Attach to the
        # root logger without wiping handlers that imported libraries may have
        # configured; the launcher's own logger does not propagate into it.
        backend_handler = logging.FileHandler(self.backend_log_path, encoding="utf-8")
        backend_handler.setFormatter(
            logging.Formatter("%(asctime)s %(levelname)s %(name)s %(message)s")
        )
        root = logging.getLogger()
        previous = getattr(self, "_backend_handler", None)
        if previous is not None and previous in root.handlers:
            root.removeHandler(previous)
            previous.close()
        root.addHandler(backend_handler)
        root.setLevel(logging.INFO)
        self._backend_handler = backend_handler
        for name in ("uvicorn", "uvicorn.error", "uvicorn.access"):
            backend_logger = logging.getLogger(name)
            backend_logger.setLevel(logging.INFO)
            backend_logger.propagate = True

    def _log_banner(self) -> None:
        log = self._log
        if log is None:
            return
        log.info("AES Lab %s launcher starting", PRODUCT_VERSION)
        log.info("startup time: %s", time.strftime("%Y-%m-%dT%H:%M:%S%z"))
        log.info("executable: %s", sys.executable)
        log.info("web assets dir: %s", resolve_web_dist_path())
        log.info("config dir: %s", self.dirs.config if self.dirs else "")
        log.info("data dir: %s", self.dirs.data if self.dirs else "")
        log.info("logs dir: %s", self.dirs.logs if self.dirs else "")
        log.info("listening: %s:%s", self.config.host, self.config.port)

    # ---- failure handling --------------------------------------------------

    def _fail(self, code: str, message: str, hint: str = "") -> None:
        if self._log is not None:
            self._log.error("launch failed (%s): %s", code, message)
            self._log.error("hint: %s", hint)
        raise LauncherError(
            code=code,
            message=message,
            hint=hint,
            log_path=str(self.log_path),
        )

    def _show_error(self, exc: LauncherError) -> None:
        text = (
            "AES Lab 启动失败\n"
            f"\n原因：{exc.message}\n"
            f"日志：{exc.log_path}\n"
            f"\n建议：\n{exc.hint or '查看日志文件确认具体原因。'}\n"
        )
        # Tests and automation set AES_LAB_NO_DIALOG (any value) to avoid a
        # blocking modal.
        if os.name == "nt" and os.environ.get(NO_DIALOG_ENV) is None:
            try:
                import ctypes

                ctypes.windll.user32.MessageBoxW(None, text, "AES Lab", 0x10)  # MB_ICONERROR
                return
            except Exception:
                pass
        # Windowed PyInstaller builds have no attached stderr; never crash on it.
        if sys.stderr is not None:
            print(text, file=sys.stderr)

    def _log_traceback(self, exc: BaseException) -> None:
        if self._log is not None:
            self._log.error("unexpected traceback:\n%s", traceback.format_exc())
        else:
            traceback.print_exc()

    # ---- main lifecycle ----------------------------------------------------

    def run(self) -> int:
        try:
            return self._run()
        except LauncherError as exc:
            self._show_error(exc)
            return 1
        except Exception as exc:  # noqa: BLE001 - top-level guard for a windowed app
            self._log_traceback(exc)
            self._show_error(
                LauncherError(
                    code="LAUNCH_UNEXPECTED",
                    message=f"未捕获异常：{exc}",
                    hint="查看启动日志确认具体原因，必要时重新安装 AES Lab。",
                    log_path=str(self.log_path),
                )
            )
            return 1

    def _run(self) -> int:
        root = resolve_data_root(install_root=self.config.install_root)
        mode = "portable" if _portable_marker() else "standard"
        dirs = resolve_dirs(install_root=root, mode=mode)
        self.dirs = dirs
        self._setup_logging(dirs)
        self._log_banner()
        log = self._log
        if log is None:  # pragma: no cover - defensive
            raise LauncherError(code="LAUNCH_LOG_FAILED", message="无法初始化日志")

        log.info("data root: %s", root)
        log.info("runtime mode: %s", mode)

        process_manager = ProcessManager(dirs.runtime)

        # 1. single instance: reuse a live instance instead of starting twice.
        # A PID being alive is not proof the backend serves the recorded port
        # (Windows recycles PIDs); verify with a short health probe first.
        lock = process_manager.read_lock()
        if lock is not None:
            pid, locked_port = lock
            if process_manager._pid_alive(pid):
                reuse_port = locked_port or self.config.port
                reuse_url = f"http://{self.config.host}:{reuse_port}"
                if wait_for_health(reuse_url, timeout=REUSE_HEALTH_TIMEOUT):
                    log.info(
                        "another instance is running (pid=%s); opening browser and exiting",
                        pid,
                    )
                    if self.config.open_browser:
                        webbrowser.open(reuse_url)
                    return 0
                log.info(
                    "lock pid=%s alive but port %s not serving; recovering stale lock",
                    pid,
                    reuse_port,
                )
                process_manager.lock_path.unlink(missing_ok=True)
            else:
                log.info("recovering stale lock (pid=%s no longer alive)", pid)
                process_manager.lock_path.unlink(missing_ok=True)

        # 2. port check: a foreign process must not silently steal our port.
        if not process_manager.port_free(self.config.port):
            self._fail(
                "LAUNCH_PORT_IN_USE",
                f"端口 {self.config.port} 已被其他程序占用",
                "停止占用该端口的程序后重试；或改用其他端口：aes ui start --port <port>",
            )

        # 3. web assets check: never launch a page that cannot render.
        web_assets = resolve_web_dist_path()
        if not (web_assets / "index.html").is_file():
            self._fail(
                "LAUNCH_WEB_ASSETS_MISSING",
                "Web 静态资源缺失（未找到 index.html）",
                "重新安装 AES Lab，或确认安装目录完整；日志已记录资源根目录。",
            )

        # 4. start backend in-process (no orphaned child process).
        services = build_product_services(
            install_root=root, mode=mode, web_assets_dir=web_assets
        )
        state = services.runtime.start(port=self.config.port)
        if state["status"] != "READY":
            self._fail(
                "LAUNCH_RUNTIME_FAILED",
                state.get("message") or "后端启动失败",
                "若提示另一个实例正在运行：aes ui stop 后重试。",
            )
        log.info("backend started (pid=%s, port=%s)", state["pid"], state["api_port"])

        app = create_app(
            services, session_store=SessionStore(), web_assets_dir=services.web_assets_dir
        )

        # log_config=None keeps uvicorn's loggers propagating to the root
        # backend.log handler; the default dictConfig would replace them with a
        # stderr StreamHandler that is None in a windowed build (dropping every
        # uvicorn diagnostic from backend.log).
        uvicorn_config = uvicorn.Config(
            app,
            host=self.config.host,
            port=self.config.port,
            log_level="info",
            log_config=None,
        )
        server = uvicorn.Server(uvicorn_config)
        server_thread = threading.Thread(target=server.run, name="aes-backend", daemon=True)
        server_thread.start()

        # 5. poll health until the API is reachable.
        url = f"http://{self.config.host}:{self.config.port}"
        ready = wait_for_health(url, self.config.timeout)
        log.info("health check: %s", "OK" if ready else "TIMEOUT")
        if not ready:
            server.should_exit = True
            self._fail(
                "LAUNCH_HEALTH_TIMEOUT",
                f"健康检查超时（{int(self.config.timeout)} 秒内后端未就绪）",
                "查看 backend.log 确认后端错误；确认 127.0.0.1 可被本机访问。",
            )

        # 6. open the browser at the actual Web UI address.
        if self.config.open_browser:
            try:
                webbrowser.open(url)
                log.info("opened browser at %s", url)
            except Exception as exc:  # noqa: BLE001
                log.warning("could not open browser: %s", exc)
        else:
            log.info("browser auto-open disabled; UI at %s", url)

        # 7. keep the lifecycle alive until the backend exits.
        server_thread.join()
        log.info("backend stopped; launcher exiting")
        return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="aes-lab-launcher", description="AES Lab launcher")
    parser.add_argument("--host", default=DEFAULT_HOST)
    parser.add_argument("--port", type=int, default=DEFAULT_PORT)
    parser.add_argument("--timeout", type=float, default=HEALTH_TIMEOUT_SECONDS)
    parser.add_argument("--install-root", default="")
    parser.add_argument("--no-browser", action="store_true", help="do not auto-open a browser")
    args = parser.parse_args(argv)
    config = LauncherConfig(
        host=args.host,
        port=args.port,
        timeout=args.timeout,
        install_root=args.install_root,
        open_browser=not args.no_browser,
    )
    return Launcher(config).run()


if __name__ == "__main__":
    sys.exit(main())
