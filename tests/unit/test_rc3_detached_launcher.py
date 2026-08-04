"""RC3 detached launcher / signal sentinel diagnostic tests."""

from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
import time
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
DIAG_DIR = REPO_ROOT / "scripts" / "diagnostics"


def _load_module(name: str):
    spec = importlib.util.spec_from_file_location(name, DIAG_DIR / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    assert spec is not None and spec.loader is not None
    spec.loader.exec_module(module)
    return module


def test_creation_flags_include_detached_and_breakaway(tmp_path: Path) -> None:
    launcher = _load_module("launch_detached_windows")
    flags = launcher.CREATION_FLAGS
    assert flags & launcher.DETACHED_PROCESS
    assert flags & launcher.CREATE_BREAKAWAY_FROM_JOB


def test_creation_flags_exclude_new_console(tmp_path: Path) -> None:
    launcher = _load_module("launch_detached_windows")
    assert not (launcher.CREATION_FLAGS & launcher.CREATE_NEW_CONSOLE)


def test_popen_kwargs_are_isolated(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    launcher = _load_module("launch_detached_windows")
    captured = {}

    class FakeProc:
        pid = 424242

    def fake_popen(command, **kwargs):
        captured["command"] = command
        captured["kwargs"] = kwargs
        return FakeProc()

    monkeypatch.setattr(launcher.subprocess, "Popen", fake_popen)
    launcher.launch(
        executable=sys.executable,
        args=["-c", "pass"],
        outdir=tmp_path,
    )
    kwargs = captured["kwargs"]
    assert kwargs["stdin"] is subprocess.DEVNULL
    assert kwargs["stdout"] is not subprocess.PIPE and hasattr(kwargs["stdout"], "write")
    assert kwargs["stderr"] is not subprocess.PIPE and hasattr(kwargs["stderr"], "write")
    assert kwargs["stdout"] is not subprocess.PIPE
    assert kwargs["stderr"] is not subprocess.PIPE
    assert kwargs["shell"] is False
    assert kwargs["close_fds"] is True
    assert Path(captured["command"][0]).is_absolute()


def test_breakaway_failure_no_silent_degradation(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    launcher = _load_module("launch_detached_windows")
    calls = {"n": 0}

    def failing_popen(*_args, **_kwargs):
        calls["n"] += 1
        import ctypes

        raise ctypes.WinError(5)  # PermissionError with winerror=5

    monkeypatch.setattr(launcher.subprocess, "Popen", failing_popen)
    record = launcher.launch(
        executable=sys.executable,
        args=["-c", "pass"],
        outdir=tmp_path,
    )
    assert record["classification"] == "BREAKAWAY_FROM_JOB_NOT_ALLOWED"
    assert record["error"]["winerror"] == 5
    assert calls["n"] == 1  # no retry / no fallback
    result = json.loads((tmp_path / "launch-result.json").read_text(encoding="utf-8"))
    assert result["classification"] == "BREAKAWAY_FROM_JOB_NOT_ALLOWED"


def test_launch_result_uses_real_child_pid(tmp_path: Path) -> None:
    launcher = _load_module("launch_detached_windows")
    record = launcher.launch(
        executable=sys.executable,
        args=["-c", "import time; time.sleep(0.4)"],
        outdir=tmp_path,
    )
    if record["classification"] == "BREAKAWAY_FROM_JOB_NOT_ALLOWED":
        assert record["pid"] is None
        return
    assert record["classification"] == "LAUNCHED"
    assert record["pid"] is not None and record["pid"] > 0
    assert (tmp_path / "job-context.json").exists()
    time.sleep(1.0)  # let the detached child exit on its own


def test_sentinel_heartbeat_and_completion_parseable(tmp_path: Path) -> None:
    sentinel = _load_module("detached_signal_sentinel")
    env = dict(os.environ)
    env["AES_SENTINEL_OUTPUT"] = str(tmp_path)
    env["AES_SENTINEL_DURATION"] = "1"
    proc = subprocess.run(
        [sys.executable, str(DIAG_DIR / "detached_signal_sentinel.py")],
        capture_output=True,
        text=True,
        env=env,
        timeout=60,
    )
    assert proc.returncode == 0, proc.stderr
    events = [
        json.loads(line)
        for line in (tmp_path / "sentinel-events.jsonl").read_text(encoding="utf-8").splitlines()
    ]
    heartbeats = [e for e in events if e.get("type") == "heartbeat"]
    assert len(heartbeats) >= 1
    status = json.loads((tmp_path / "sentinel-status.json").read_text(encoding="utf-8"))
    assert status["completed"] is True
    assert (tmp_path / "sentinel-exit-code.txt").read_text(encoding="utf-8").strip() == "0"
    assert (
        sentinel.classify_sentinel(
            exit_code=0, events=events, completed=True, min_heartbeats=1
        )
        == "DETACHED_LAUNCHER_SIGNAL_ISOLATION_PASS"
    )


def test_signal_event_prevents_pass(tmp_path: Path) -> None:
    sentinel = _load_module("detached_signal_sentinel")
    events = [
        {"type": "heartbeat", "seq": 0},
        {"type": "signal", "signal_number": 2, "signal_name": "SIGINT"},
    ]
    assert (
        sentinel.classify_sentinel(exit_code=2, events=events, completed=False, min_heartbeats=1)
        == "DETACHED_LAUNCHER_SIGNAL_ISOLATION_FAILED"
    )


def test_sigint_handler_records_and_exits(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    sentinel = _load_module("detached_signal_sentinel")
    sentinel._events_path = tmp_path / "events.jsonl"
    sentinel._exit_code_path = tmp_path / "exit.txt"
    with pytest.raises(SystemExit) as excinfo:
        sentinel.handle_signal(2, None)
    assert excinfo.value.code == 2
    event = json.loads((tmp_path / "events.jsonl").read_text(encoding="utf-8").splitlines()[0])
    assert event["type"] == "signal" and event["signal_name"] == "SIGINT"
    assert (tmp_path / "exit.txt").read_text(encoding="utf-8").strip() == "2"


def test_launch_result_includes_pids_and_descendants(tmp_path: Path) -> None:
    launcher = _load_module("launch_detached_windows")
    launcher.launch(
        executable=sys.executable,
        args=["-c", "import time; time.sleep(0.4)"],
        outdir=tmp_path,
    )
    record = json.loads((tmp_path / "launch-result.json").read_text(encoding="utf-8"))
    if record["classification"] == "BREAKAWAY_FROM_JOB_NOT_ALLOWED":
        return
    assert record["launcher_pid"] == os.getpid()
    assert record["popen_pid"] == record["pid"]
    assert record["popen_pid"] > 0
    assert isinstance(record["descendant_process_tree"], list)
    assert (tmp_path / "job-context.json").exists()
    time.sleep(1.0)


def test_snapshot_descendants_finds_chain(tmp_path: Path) -> None:
    launcher = _load_module("launch_detached_windows")
    grandchild = "import time; time.sleep(6)"
    child = (
        "import subprocess,sys,time; "
        "subprocess.Popen([sys.executable,'-c'," + repr(grandchild) + "]); "
        "time.sleep(6)"
    )
    root = subprocess.Popen([sys.executable, "-c", child])
    try:
        time.sleep(2.0)
        descendants = launcher.snapshot_descendants(root.pid)
        pids = {int(d["pid"]): int(d["ppid"]) for d in descendants}
        child_pids = [pid for pid, ppid in pids.items() if ppid == root.pid]
        assert child_pids, "no direct child found"
        assert any(ppid in child_pids for ppid in pids.values()), "no grandchild found"
    finally:
        if root.poll() is None:
            subprocess.run(
                ["taskkill", "/PID", str(root.pid), "/T", "/F"],
                capture_output=True,
            )
