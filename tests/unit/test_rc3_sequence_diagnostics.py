"""RC3 sequence diagnostic infrastructure tests (diagnostic tooling only)."""

from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
import time
from datetime import datetime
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


def _env_for(**overrides: str) -> dict[str, str]:
    env = dict(os.environ)
    env["PYTHONPATH"] = str(DIAG_DIR) + os.pathsep + env.get("PYTHONPATH", "")
    for key, value in overrides.items():
        env[key] = str(value)
    return env


def _write_passing_test(root: Path, name: str = "test_seq_ok.py") -> Path:
    (root / name).write_text("def test_ok():\n    assert True\n", encoding="utf-8")
    return root / name


def _run_sequence_plugin(tmp_path: Path) -> dict:
    _write_passing_test(tmp_path)
    state_file = tmp_path / "sequence-state.jsonl"
    cmd = [
        sys.executable,
        "-m",
        "pytest",
        "-p",
        "no:cacheprovider",
        "-p",
        "rc3_sequence_state_plugin",
        "--basetemp",
        str(tmp_path / "bt"),
    ]
    result = subprocess.run(
        cmd,
        cwd=tmp_path,
        env=_env_for(AES_RC3_SEQUENCE_STATE_OUTPUT=str(state_file)),
        capture_output=True,
        text=True,
        timeout=120,
    )
    return {"returncode": result.returncode, "stdout": result.stdout, "stderr": result.stderr, "state": state_file}


def test_timestamp_generates_on_windows(tmp_path: Path) -> None:
    run = _run_sequence_plugin(tmp_path)
    assert run["returncode"] == 0, run["stderr"]
    assert run["state"].exists()
    assert run["state"].read_text(encoding="utf-8").strip() != ""


def test_timestamp_is_valid_iso8601(tmp_path: Path) -> None:
    run = _run_sequence_plugin(tmp_path)
    first = json.loads(run["state"].read_text(encoding="utf-8").splitlines()[0])
    parsed = datetime.fromisoformat(first["timestamp"])
    assert parsed.tzinfo is not None  # timezone-aware ISO 8601


def test_jsonl_lines_are_parseable(tmp_path: Path) -> None:
    run = _run_sequence_plugin(tmp_path)
    lines = run["state"].read_text(encoding="utf-8").splitlines()
    assert len(lines) >= 6
    for line in lines:
        entry = json.loads(line)
        assert entry["nodeid"].endswith("test_seq_ok.py::test_ok")


def test_plugin_no_longer_uses_strftime() -> None:
    source = (DIAG_DIR / "rc3_sequence_state_plugin.py").read_text(encoding="utf-8")
    assert "strftime" not in source


def test_field_capture_exception_does_not_fail_test(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    plugin = _load_module("rc3_sequence_state_plugin")
    state_file = tmp_path / "state.jsonl"
    monkeypatch.setenv("AES_RC3_SEQUENCE_STATE_OUTPUT", str(state_file))
    import threading

    def _boom():
        raise RuntimeError("thread capture failed")

    monkeypatch.setattr(plugin.threading, "enumerate", _boom)
    plugin._record("tests/x.py::test_x", "setup", "before")  # must not raise
    entry = json.loads(state_file.read_text(encoding="utf-8").splitlines()[0])
    assert isinstance(entry["active_thread_count"], dict)
    assert "capture_error" in entry["active_thread_count"]


def test_keyboard_interrupt_not_captured(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    plugin = _load_module("rc3_sequence_state_plugin")
    state_file = tmp_path / "state.jsonl"
    monkeypatch.setenv("AES_RC3_SEQUENCE_STATE_OUTPUT", str(state_file))
    import threading

    def _interrupt():
        raise KeyboardInterrupt()

    monkeypatch.setattr(plugin.threading, "enumerate", _interrupt)
    with pytest.raises(KeyboardInterrupt):
        plugin._record("tests/x.py::test_x", "setup", "before")
    assert not state_file.exists()  # nothing was written before the interrupt


def test_setup_call_teardown_before_after_records(tmp_path: Path) -> None:
    run = _run_sequence_plugin(tmp_path)
    assert run["returncode"] == 0
    events = [json.loads(line) for line in run["state"].read_text(encoding="utf-8").splitlines()]
    node = "test_seq_ok.py::test_ok"
    expected = {
        ("setup", "before"),
        ("setup", "after"),
        ("call", "before"),
        ("call", "after"),
        ("teardown", "before"),
        ("teardown", "after"),
    }
    actual = {(e["phase"], e["event"]) for e in events if e["nodeid"].endswith(node)}
    assert expected <= actual


def test_process_tree_recursion_finds_multiple_levels(tmp_path: Path) -> None:
    grandchild = "import time; time.sleep(8)"
    child = (
        "import subprocess,sys,time; "
        "subprocess.Popen([sys.executable,'-c'," + repr(grandchild) + "]); "
        "time.sleep(8)"
    )
    root = subprocess.Popen([sys.executable, "-c", child])
    try:
        time.sleep(2.0)  # allow child -> grandchild chain to form
        json_path = tmp_path / "tree.json"
        txt_path = tmp_path / "tree.txt"
        result = subprocess.run(
            [
                "powershell.exe",
                "-NoProfile",
                "-ExecutionPolicy",
                "Bypass",
                "-File",
                str(DIAG_DIR / "rc3-process-tree.ps1"),
                "-RootPid",
                str(root.pid),
                "-JsonPath",
                str(json_path),
                "-TxtPath",
                str(txt_path),
            ],
            capture_output=True,
            text=True,
            timeout=60,
        )
        assert result.returncode == 0, result.stderr
        data = json.loads(json_path.read_text(encoding="utf-8"))
        assert data["descendant_count"] >= 2
        pids = {int(p["ProcessId"]): int(p["ParentProcessId"]) for p in data["processes"]}
        child_pids = [pid for pid, ppid in pids.items() if ppid == root.pid]
        assert child_pids, "no direct child found"
        grand_pids = [pid for pid, ppid in pids.items() if ppid in child_pids]
        assert grand_pids, "no grandchild found (recursion depth < 2)"
    finally:
        if root.poll() is None:
            subprocess.run(
                ["taskkill", "/PID", str(root.pid), "/T", "/F"],
                capture_output=True,
            )


def test_process_tree_no_descendant_marker(tmp_path: Path) -> None:
    json_path = tmp_path / "tree.json"
    txt_path = tmp_path / "tree.txt"
    result = subprocess.run(
        [
            "powershell.exe",
            "-NoProfile",
            "-ExecutionPolicy",
            "Bypass",
            "-File",
            str(DIAG_DIR / "rc3-process-tree.ps1"),
            "-RootPid",
            "999999999",
            "-JsonPath",
            str(json_path),
            "-TxtPath",
            str(txt_path),
        ],
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert result.returncode == 0, result.stderr
    data = json.loads(json_path.read_text(encoding="utf-8"))
    assert data["descendant_count"] == 0
    assert "NO_DESCENDANT_PROCESS_FOUND" in txt_path.read_text(encoding="utf-8")


def _classifier():
    return _load_module("rc3_sequence_classifier")


def test_plugin_failure_classified_as_plugin_failure(tmp_path: Path) -> None:
    stdout = tmp_path / "stdout.log"
    stdout.write_text(
        "tests/x.py::test_x ERROR\n"
        "rc3_sequence_state_plugin.py:38: ValueError: Invalid format string\n",
        encoding="utf-8",
    )
    classifier = _classifier()
    assert (
        classifier.classify_case(1, stdout=str(stdout.read_text(encoding="utf-8")))
        == "DIAGNOSTIC_PLUGIN_FAILURE"
    )


def test_product_assertion_not_plugin(tmp_path: Path) -> None:
    stdout = tmp_path / "stdout.log"
    stdout.write_text(
        "tests/x.py::test_x FAILED\n"
        "assert 1 == 2\n"
        "AssertionError\n",
        encoding="utf-8",
    )
    state = tmp_path / "state.jsonl"
    state.write_text('{"timestamp":"2026-01-01T00:00:00.000+00:00"}\n', encoding="utf-8")
    classifier = _classifier()
    assert (
        classifier.classify_case(1, stdout=str(stdout.read_text(encoding="utf-8")), state_path=state)
        == "PRODUCT_TEST_FAILURE"
    )


def test_exit_code_2_classified_as_interrupted(tmp_path: Path) -> None:
    classifier = _classifier()
    assert classifier.classify_case(2, stdout="", state_path=None) == "TEST_EXECUTION_INTERRUPTED"
