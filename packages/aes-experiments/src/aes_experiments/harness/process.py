"""Controlled subprocess execution: argv-only, timeout, tree cleanup (S5)."""

from __future__ import annotations

import os
import shlex
import signal
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

from aes_core.paths import is_within_root
from aes_experiments.errors import RunnerSecurityError
from aes_experiments.harness.base import RunOutcome
from aes_experiments.harness.environment import build_child_env
from aes_experiments.paths import validate_platform_safe_segment

ALLOWED_EXECUTABLE_BASENAMES = {"python", "python3", "pytest", "py", "uv", "pip", "pip3"}

# Sensitive argv fragments are replaced before logging / reporting.
SENSITIVE_ARG_MARKERS = (
    "token=",
    "api_key=",
    "apikey=",
    "secret=",
    "password=",
    "authorization=",
)
REDACTED = "[redacted]"


def redact_argv(argv: list[str]) -> list[str]:
    """Redact sensitive parameters while preserving full argv for audit."""
    redacted: list[str] = []
    for index, arg in enumerate(argv):
        lowered = arg.lower()
        if any(marker in lowered for marker in SENSITIVE_ARG_MARKERS):
            name, _sep, _value = arg.partition("=")
            redacted.append(f"{name}={REDACTED}")
            continue
        if index > 0 and argv[index - 1] in (
            "--token",
            "--api-key",
            "--secret",
            "--password",
            "--authorization",
        ):
            redacted.append(REDACTED)
            continue
        redacted.append(arg)
    return redacted


class ProcessRunner:
    """Runs argv arrays without a shell, with timeout and process-tree cleanup."""

    def __init__(
        self,
        *,
        default_timeout: float = 120.0,
        max_output_bytes: int = 8 * 1024 * 1024,
        allow_shell: bool = False,
        allowlist: set[str] | None = None,
    ) -> None:
        self.default_timeout = default_timeout
        self.max_output_bytes = max_output_bytes
        self.allow_shell = allow_shell
        self.allowlist = set(ALLOWED_EXECUTABLE_BASENAMES) | set(allowlist or ())
        self.allowlist.add(Path(sys.executable).name)

    def validate_argv(self, argv: list[str], workspace_root: Path) -> None:
        if not isinstance(argv, list) or not argv:
            raise RunnerSecurityError(
                "manifest commands must be non-empty argv arrays",
                details={"argv": argv},
            )
        for item in argv:
            if not isinstance(item, str) or not item:
                raise RunnerSecurityError(
                    "manifest commands must contain only non-empty strings",
                    details={"argv": argv},
                )
            if item.startswith("$") or item.startswith("`") or "`" in item:
                raise RunnerSecurityError(
                    "command substitution is not allowed in manifest argv",
                    details={"argv": argv},
                )
            if any(control in item for control in ("\x00", "\r", "\n")):
                raise RunnerSecurityError(
                    "control characters are not allowed in manifest argv",
                    details={"argv": argv},
                )
        executable = argv[0]
        basename = Path(executable).name
        if basename in self.allowlist:
            return
        candidate = Path(executable)
        if candidate.is_absolute():
            if not is_within_root(workspace_root, candidate):
                raise RunnerSecurityError(
                    f"executable {executable} is outside the workspace",
                    details={"workspace": str(workspace_root)},
                )
            return
        if "/" in executable or "\\" in executable or ".." in executable:
            resolved = (workspace_root / executable).resolve(strict=False)
            if not is_within_root(workspace_root, resolved):
                raise RunnerSecurityError(
                    f"executable {executable} resolves outside the workspace",
                    details={"workspace": str(workspace_root)},
                )
            if any(
                not validate_platform_safe_segment(part)
                for part in Path(executable).parts
            ):
                raise RunnerSecurityError(
                    f"executable {executable} contains unsafe path segments",
                    details={"argv": argv},
                )
            return
        raise RunnerSecurityError(
            f"executable {executable} is not allowlisted",
            details={"argv": redact_argv(argv)},
        )

    def run(
        self,
        argv: list[str],
        *,
        cwd: Path,
        timeout: float | None = None,
        stdout_path: Path | None = None,
        stderr_path: Path | None = None,
        env: dict[str, str] | None = None,
    ) -> RunOutcome:
        self.validate_argv(argv, cwd)
        if self.allow_shell and self._is_shell_argv(argv):
            raise RunnerSecurityError(
                "shell runner is disabled by default; explicit approval required",
                details={"argv": redact_argv(argv)},
            )
        limit = timeout if timeout is not None else self.default_timeout
        child_env = build_child_env(cwd, allowlist=set(env or {}))
        if env:
            for name, value in env.items():
                child_env[name] = value

        stdout_handle = stdout_path.open("wb") if stdout_path else None
        stderr_handle = stderr_path.open("wb") if stderr_path else None
        started = time.monotonic()
        process = None
        try:
            kwargs: dict[str, Any] = {
                "cwd": str(cwd),
                "env": child_env,
                "shell": False,
                "stdin": subprocess.DEVNULL,
                "stdout": stdout_handle or subprocess.DEVNULL,
                "stderr": stderr_handle or subprocess.DEVNULL,
            }
            if os.name == "nt":
                kwargs["creationflags"] = getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
            else:
                kwargs["start_new_session"] = True
            process = subprocess.Popen(argv, **kwargs)
            try:
                process.wait(timeout=limit)
            except subprocess.TimeoutExpired:
                _terminate_tree(process)
                return RunOutcome(
                    exit_code=None,
                    completed=False,
                    timed_out=True,
                    interrupted=False,
                    stdout_path=str(stdout_path) if stdout_path else None,
                    stderr_path=str(stderr_path) if stderr_path else None,
                    error=f"process timed out after {limit}s",
                    resource_usage={"timeout": limit},
                )
            return RunOutcome(
                exit_code=process.returncode,
                completed=process.returncode == 0,
                timed_out=False,
                interrupted=False,
                stdout_path=str(stdout_path) if stdout_path else None,
                stderr_path=str(stderr_path) if stderr_path else None,
                resource_usage={"elapsed_seconds": round(time.monotonic() - started, 3)},
            )
        except (OSError, subprocess.SubprocessError) as exc:
            return RunOutcome(
                exit_code=None,
                completed=False,
                timed_out=False,
                interrupted=True,
                stdout_path=str(stdout_path) if stdout_path else None,
                stderr_path=str(stderr_path) if stderr_path else None,
                error=str(exc),
                resource_usage={"elapsed_seconds": round(time.monotonic() - started, 3)},
            )
        finally:
            if stdout_handle is not None:
                stdout_handle.close()
            if stderr_handle is not None:
                stderr_handle.close()

    @staticmethod
    def _is_shell_argv(argv: list[str]) -> bool:
        """Detect argv that would need shell interpretation."""
        basename = Path(argv[0]).name
        if basename in ("sh", "bash", "zsh", "cmd", "powershell", "pwsh"):
            return True
        return False


def _terminate_tree(process: subprocess.Popen) -> None:
    """Kill the process tree started by `process` (cross-platform best effort)."""
    try:
        if process.poll() is not None:
            return
        if os.name == "nt":
            subprocess.run(
                ["taskkill", "/PID", str(process.pid), "/T", "/F"],
                capture_output=True,
                timeout=15,
                check=False,
            )
        else:
            os.killpg(os.getpgid(process.pid), signal.SIGKILL)
    except (OSError, subprocess.SubprocessError):
        try:
            process.kill()
        except OSError:
            pass
