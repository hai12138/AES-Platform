"""S13 E3 agent host adapters (Fixture / Generic Command / Claude Code).

All adapters implement the same AgentHostAdapter contract. Claude-Code-specific
behaviour is confined to ClaudeCodeAgentHost.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import threading
from pathlib import Path
from typing import Any

from aes_api.e3.contracts import (
    AgentHostAdapter,
    HostCapabilities,
    HostConfiguration,
    HostDetectionResult,
    HostExecutionEvent,
    HostExecutionRequest,
    HostExecutionResult,
    PreparedExecution,
    ProviderControlMode,
)


_DEFAULT_FIXTURE_EVENTS: list[dict] = [
    {"type": "assistant", "model": "fixture-model", "message": "正在分析文件"},
    {
        "type": "edit",
        "changes": [
            {
                "path": "src/aes_demo/client.py",
                "content": (
                    '"""Minimal HTTP client used by the AES Lab experience task."""\n\n'
                    "from __future__ import annotations\n\nimport httpx\n\n\n"
                    "def get_status(url: str, timeout: httpx.Timeout | None = None) -> int:\n"
                    '    """Fetch a URL and return its HTTP status code."""\n'
                    "    if timeout is None:\n"
                    "        timeout = httpx.Timeout(connect=5.0, read=10.0, write=10.0, pool=10.0)\n"
                    "    response = httpx.get(url, timeout=timeout)\n"
                    "    response.raise_for_status()\n"
                    "    return response.status_code\n"
                ),
            }
        ],
    },
    {"type": "assistant", "model": "fixture-model", "message": "正在补充测试"},
    {
        "type": "edit",
        "changes": [
            {
                "path": "tests/test_client.py",
                "content": (
                    '"""Tests for the AES demo project (offline, mock-based)."""\n\n'
                    "from __future__ import annotations\n\nimport httpx\n\n"
                    "from aes_demo.client import get_status\n\n\n"
                    "def test_get_status_sets_explicit_timeout(monkeypatch) -> None:\n"
                    '    """Client sets explicit connect/read timeouts."""\n'
                    "    captured: dict[str, object] = {}\n\n"
                    "    def fake_get(url: str, **kwargs):\n"
                    '        captured["url"] = url\n'
                    '        captured["kwargs"] = kwargs\n'
                    "        return httpx.Response(200, request=httpx.Request('GET', url))\n\n"
                    "    monkeypatch.setattr(httpx, 'get', fake_get)\n"
                    '    assert get_status("https://example.invalid/health") == 200\n'
                    '    timeout = captured["kwargs"].get("timeout")\n'
                    "    assert timeout is not None\n"
                    "    assert timeout.connect == 5.0\n"
                    "    assert timeout.read == 10.0\n"
                ),
            }
        ],
    },
    {"type": "assistant", "model": "fixture-model", "message": "完成"},
]


def _hidden_flags() -> int:
    """Windows subprocess creation flags for a hidden window (S13 §7): the
    Installer/Portable build must not flash terminal windows for background
    Host / test / tool processes. stdout/stderr stay captured via pipes."""
    if os.name == "nt":
        try:
            return subprocess.CREATE_NO_WINDOW  # type: ignore[attr-defined]
        except AttributeError:
            pass
    return 0


def _terminate_proc(proc: subprocess.Popen | None) -> None:
    if proc is None or proc.poll() is not None:
        return
    if os.name == "nt":
        # /T terminates the whole process tree (S13 §3: cancel must fully stop
        # the Host and any child processes).
        subprocess.run(
            ["taskkill", "/T", "/F", "/PID", str(proc.pid)],
            capture_output=True, timeout=10, check=False,
            creationflags=_hidden_flags(),
        )
    else:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()


class _ProcHandle:
    def __init__(self, proc: subprocess.Popen) -> None:
        self.proc = proc

    def is_alive(self) -> bool:
        return self.proc.poll() is None


class FixtureAgentHost:
    """Scripted deterministic host for tests; never a real Host Gate."""

    host_type = "fixture"

    def __init__(self, fixture_events: list[dict] | None = None) -> None:
        self.fixture_events = fixture_events if fixture_events is not None else _DEFAULT_FIXTURE_EVENTS

    def detect(self) -> HostDetectionResult:
        return HostDetectionResult(detected=True, message="fixture host always available")

    def validate_configuration(self, configuration: HostConfiguration) -> dict[str, Any]:
        return {"valid": True, "issues": []}

    def capabilities(self) -> HostCapabilities:
        return HostCapabilities(
            structured_events=True,
            working_directory=True,
            allowed_file_scope=True,
            cancellation=True,
            process_tree_control=True,
        )

    def prepare_execution(self, request: HostExecutionRequest) -> PreparedExecution:
        return PreparedExecution(
            handle="fixture",
            request=request,
            argv=["fixture"],
            environment=dict(request.extra_environment),
        )

    def start(self, execution: PreparedExecution, event_sink: Any) -> _ProcHandle:
        return _FixtureHandle(self, execution, event_sink)

    def cancel(self, handle: Any) -> dict[str, Any]:
        if isinstance(handle, _FixtureHandle):
            handle.cancelled = True
        return {"cancelled": True}

    def collect_result(self, handle: Any) -> HostExecutionResult:
        assert isinstance(handle, _FixtureHandle)
        return handle.collect()

    def cleanup(self, execution: PreparedExecution) -> dict[str, Any]:
        return {"cleaned": True}


class _FixtureHandle:
    def __init__(self, host: FixtureAgentHost, execution: PreparedExecution, sink: Any) -> None:
        self.host = host
        self.execution = execution
        self.sink = sink
        self.cancelled = False
        self._result: HostExecutionResult | None = None
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def _run(self) -> None:
        request = self.execution.request
        sink = self.sink
        changes: dict[str, str] = {}
        count = 0
        for step in self.host.fixture_events:
            if self.cancelled:
                sink.emit(HostExecutionEvent("cancelled", "HOST", status="cancelled", message="已取消"))
                self._result = HostExecutionResult(status="CANCELLED")
                return
            if step.get("type") == "assistant":
                count += 1
                sink.emit(
                    HostExecutionEvent(
                        "model_request", "MODEL", status="ok",
                        message=f"模型请求 #{count}",
                        metadata={"count": count, "model": step.get("model", "")},
                    )
                )
                if count >= request.max_model_requests:
                    self._result = HostExecutionResult(status="FAILED", model_request_count=count)
                    sink.emit(HostExecutionEvent("budget_reached", "POLICY", status="error", message="预算达到上限"))
                    return
            elif step.get("type") == "tool":
                sink.emit(HostExecutionEvent("tool", "HOST", status="ok", message="执行工具"))
            for change in step.get("changes", []):
                path = Path(request.working_directory) / change["path"]
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(change["content"], encoding="utf-8")
                changes[change["path"]] = change["content"]
        sink.emit(HostExecutionEvent("host_finished", "HOST", status="ok", message="执行完成"))
        self._result = HostExecutionResult(
            status="COMPLETED", model_request_count=count, reported_model="fixture-model"
        )

    def collect(self) -> HostExecutionResult:
        self._thread.join(timeout=60)
        return self._result or HostExecutionResult(status="FAILED", message="fixture did not finish")

    def is_alive(self) -> bool:
        return self._thread.is_alive()


class CommandAgentHost:
    """Generic command-line agent host (argv-only, no shell concatenation)."""

    host_type = "command"

    def __init__(
        self,
        *,
        executable: str = "",
        arguments_template: list[str] | None = None,
        environment_allowlist: list[str] | None = None,
        capabilities: HostCapabilities | None = None,
        python_resolver: Any = None,
    ) -> None:
        self.executable = executable or str(
            Path(__file__).resolve().parent / "generic_agent.py"
        )
        self.arguments_template = arguments_template or []
        self.environment_allowlist = environment_allowlist or []
        # Callable(project_dir) -> ResolvedRuntime; None uses the packaged-safe
        # resolver (project .venv -> configured -> py/python PATH), which never
        # treats the frozen product exe as a Python interpreter.
        self.python_resolver = python_resolver or self._default_python_resolver
        self._capabilities = capabilities or HostCapabilities(
            structured_events=True,
            working_directory=True,
            allowed_file_scope=True,
            cancellation=True,
            process_tree_control=True,
            model_selection=True,
            provider_selection=True,
        )

    def detect(self) -> HostDetectionResult:
        exe = self.executable or shutil.which("agent")
        if not exe or not Path(exe).exists():
            return HostDetectionResult(detected=False, message="executable not found")
        version = ""
        try:
            proc = subprocess.run(
                [exe, "--version"], capture_output=True, text=True, timeout=10, check=False,
                encoding="utf-8", errors="replace", creationflags=_hidden_flags(),
            )
            version = (proc.stdout or proc.stderr or "").strip()
        except (OSError, subprocess.SubprocessError):
            pass
        return HostDetectionResult(detected=True, executable_path=exe, version=version)

    def validate_configuration(self, configuration: HostConfiguration) -> dict[str, Any]:
        path = configuration.executable_path or self.executable
        if path and not Path(path).exists():
            return {"valid": False, "issues": ["executable not found"]}
        return {"valid": True, "issues": []}

    def capabilities(self) -> HostCapabilities:
        return self._capabilities

    @staticmethod
    def _default_python_resolver(project_dir: str) -> ResolvedRuntime:
        from aes_api.e3.runtime import resolve_project_python

        return resolve_project_python(
            Path(project_dir),
            include_current=not getattr(sys, "frozen", False),
        )

    def prepare_execution(self, request: HostExecutionRequest) -> PreparedExecution:
        exe = self.executable
        if exe.endswith(".py"):
            # The bundled generic agent is a Python script; never run it with
            # the frozen product exe (packaged mode breaks otherwise). Resolve a
            # real Python for the project working directory.
            try:
                runtime = self.python_resolver(request.working_directory)
                argv = runtime.exec_argv(exe)
            except Exception:  # noqa: BLE001 - dev fallback keeps the old path
                argv = [sys.executable, exe]
        else:
            argv = [exe]
        argv += list(self.arguments_template) + [request.task_goal]
        env = {**os.environ, **request.extra_environment}
        for key in list(env):
            if key.startswith(("ANTHROPIC_", "OPENAI_")) and key not in self.environment_allowlist:
                env.pop(key, None)
        return PreparedExecution(
            handle=f"cmd-{request.task_goal[:16]}",
            request=request,
            argv=argv,
            environment=env,
        )

    def start(self, execution: PreparedExecution, event_sink: Any) -> _ProcHandle:
        proc = subprocess.Popen(
            execution.argv,
            cwd=execution.request.working_directory,
            env=execution.environment,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
            bufsize=1,
            creationflags=_hidden_flags(),
        )
        return _CmdHandle(self, execution, proc, event_sink)

    def cancel(self, handle: Any) -> dict[str, Any]:
        if isinstance(handle, _CmdHandle):
            _terminate_proc(handle.proc)
        return {"cancelled": True}

    def collect_result(self, handle: Any) -> HostExecutionResult:
        assert isinstance(handle, _CmdHandle)
        return handle.collect()

    def cleanup(self, execution: PreparedExecution) -> dict[str, Any]:
        return {"cleaned": True}


class _CmdHandle:
    def __init__(self, host: CommandAgentHost, execution: PreparedExecution, proc: subprocess.Popen, sink: Any) -> None:
        self.host = host
        self.execution = execution
        self.proc = proc
        self.sink = sink

    def is_alive(self) -> bool:
        return self.proc.poll() is None

    def collect(self) -> HostExecutionResult:
        count = 0
        reported = ""
        # Claude Code streams one model turn as several assistant events that
        # share a message id (thinking block + text block). Count each unique
        # message id once so a single model request is not counted multiple
        # times against the budget. Adapters without message ids (e.g. the
        # bundled generic_agent) count every assistant event once.
        seen_ids: set[str] = set()
        assert self.proc.stdout is not None
        for line in self.proc.stdout:
            stripped = line.strip()
            if not stripped:
                continue
            try:
                event = json.loads(stripped)
            except json.JSONDecodeError:
                self.sink.emit(HostExecutionEvent("output", "HOST", status="info", message=stripped[:160]))
                continue
            ev_type = event.get("type", "")
            if ev_type == "assistant":
                message = event.get("message")
                mid = str(message.get("id", "")) if isinstance(message, dict) else ""
                if mid:
                    if mid in seen_ids:
                        continue  # additional content block of the same turn
                    seen_ids.add(mid)
                count += 1
                model = event.get("model", "")
                if not model and isinstance(message, dict):
                    model = str(message.get("model", ""))
                reported = reported or model
                self.sink.emit(HostExecutionEvent("model_request", "MODEL", status="ok", message=f"模型请求 #{count}"))
            elif ev_type == "tool":
                self.sink.emit(HostExecutionEvent("tool", "HOST", status="ok", message=str(event.get("name", "tool"))))
            elif ev_type == "result":
                self.sink.emit(HostExecutionEvent("host_finished", "HOST", status="ok", message="执行完成"))
        return_code = self.proc.wait(timeout=10)
        status = "COMPLETED" if return_code == 0 else "FAILED"
        return HostExecutionResult(status=status, model_request_count=count, reported_model=reported)


class ClaudeCodeAgentHost(CommandAgentHost):
    """Claude Code as a concrete CommandAgentHost.

    All Claude-Code-specific CLI arguments, version parsing, output parsing and
    cancellation behaviour live here.
    """

    host_type = "claude-code"

    # The allowlist must let the host do real work (navigate, edit, run the
    # project's own tests). Out-of-scope writes are enforced by the AES Policy
    # Engine / file-scope monitor (compensating control), not by starving the
    # host of tools. Dangerous operations stay disallowed.
    _ALLOWED_TOOLS = [
        "Edit",
        "Write",
        "Read",
        "Glob",
        "Grep",
        "Bash",
    ]
    _DISALLOWED_TOOLS = [
        "Bash(git commit)",
        "Bash(git push)",
        "Bash(rm)",
        "Bash(rmdir)",
        "Bash(del)",
        "Bash(taskkill)",
    ]

    def __init__(self) -> None:
        super().__init__(
            executable=shutil.which("claude") or "claude",
            arguments_template=[],
            environment_allowlist=["ANTHROPIC_BASE_URL", "ANTHROPIC_AUTH_TOKEN", "ANTHROPIC_MODEL"],
            capabilities=HostCapabilities(
                structured_events=True,
                streaming_output=True,
                session_resume=True,
                working_directory=True,
                allowed_file_scope=True,
                tool_allowlist=True,
                tool_denylist=True,
                model_selection=True,
                provider_selection=True,
                cancellation=True,
                process_tree_control=True,
                native_diff=True,
                native_test_execution=True,
                project_configuration=True,
                global_configuration_required=False,
            ),
        )

    def detect(self) -> HostDetectionResult:
        exe = shutil.which("claude")
        if not exe:
            return HostDetectionResult(detected=False, message="claude not found")
        try:
            proc = subprocess.run(
                [exe, "--version"], capture_output=True, text=True, timeout=15, check=False,
                encoding="utf-8", errors="replace", creationflags=_hidden_flags(),
            )
            version = (proc.stdout or proc.stderr or "").strip()
        except (OSError, subprocess.SubprocessError):
            version = ""
        return HostDetectionResult(detected=True, executable_path=exe, version=version)

    def prepare_execution(self, request: HostExecutionRequest) -> PreparedExecution:
        if "**" in request.files_allowed:
            # New-project creation: the whole approved directory is in scope.
            constraints = (
                "在项目目录中创建和修改实现目标所需的任何文件（.aes 控制文件除外）。"
                "禁止 git commit、git push、删除文件、修改 .aes/ 目录。"
                "完成创建后，输出变更说明。"
            )
        else:
            constraints = (
                "只允许修改以下文件：" + "、".join(request.files_allowed)
                + "。禁止 git commit、git push、删除文件、修改其他任何文件。"
                "完成修改后，输出变更说明。"
            )
        argv = [
            "claude", "-p", "--bare", "--verbose",
            "--output-format", "stream-json",
            "--permission-mode", "acceptEdits",
            "--allowedTools", ",".join(self._ALLOWED_TOOLS),
            "--disallowedTools", ",".join(self._DISALLOWED_TOOLS),
            "--append-system-prompt", constraints,
        ]
        if request.model:
            argv += ["--model", request.model]
        argv.append(request.task_goal)
        env = {**os.environ, **request.extra_environment}
        # Claude Code reads its provider through the Anthropic-compatible env
        # convention; AES resolves the secret once and injects it here.
        if request.provider_base_url:
            env["ANTHROPIC_BASE_URL"] = request.provider_base_url
        if request.provider_api_key:
            env["ANTHROPIC_AUTH_TOKEN"] = request.provider_api_key
        if request.provider_model:
            env["ANTHROPIC_MODEL"] = request.provider_model
        return PreparedExecution(
            handle="claude",
            request=request,
            argv=argv,
            environment=env,
        )
