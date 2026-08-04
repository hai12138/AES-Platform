"""RC3 JSON Launch Spec protocol tests (detached launcher infrastructure)."""

from __future__ import annotations

import hashlib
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


def _write_spec(spec: dict, path: Path) -> Path:
    path.write_text(json.dumps(spec, ensure_ascii=False), encoding="utf-8")
    return path


TRICKY_ARGS = [
    "plain",
    "value with spaces",
    "中文参数",
    "backslash\\path",
    "--option=value",
    'embedded"quote',
    "trailing-backslash\\",
]


def _launch_probe(tmp_path: Path, args: list[str], spec_overrides: dict | None = None) -> dict:
    launcher = _load_module("launch_detached_windows")
    probe = DIAG_DIR / "detached_argv_probe.py"
    out_file = tmp_path / "probe-out.json"
    spec = {
        "schema_version": 1,
        "executable": str(Path(sys.executable).resolve()),
        "args": [str(probe), *args],
        "cwd": str(tmp_path.resolve()),
        "stdin": "DEVNULL",
        "stdout": str(tmp_path / "probe-stdout.log"),
        "stderr": str(tmp_path / "probe-stderr.log"),
        "environment": {"AES_ARGV_PROBE_OUTPUT": str(out_file)},
    }
    if spec_overrides:
        spec.update(spec_overrides)
    spec_path = _write_spec(spec, tmp_path / "spec.json")
    launcher.launch_from_spec(spec_path=spec_path, outdir=tmp_path)

    deadline = time.time() + 30
    while time.time() < deadline and not out_file.exists():
        time.sleep(0.5)
    assert out_file.exists(), "probe output not written"
    probe_data = json.loads(out_file.read_text(encoding="utf-8"))
    launch_result = json.loads((tmp_path / "launch-result.json").read_text(encoding="utf-8"))
    return {"probe": probe_data, "launch_result": launch_result, "spec": spec, "spec_path": spec_path}


def test_args_roundtrip_through_json_spec(tmp_path: Path) -> None:
    data = _launch_probe(tmp_path, ["plain", "second"])
    assert data["probe"]["argv"] == ["plain", "second"]
    assert data["launch_result"]["args"][2:] == ["plain", "second"]


def test_empty_args_rejected(tmp_path: Path) -> None:
    launcher = _load_module("launch_detached_windows")
    spec = {
        "schema_version": 1,
        "executable": str(Path(sys.executable).resolve()),
        "args": [],
        "cwd": str(tmp_path.resolve()),
        "stdin": "DEVNULL",
        "stdout": str(tmp_path / "o.log"),
        "stderr": str(tmp_path / "e.log"),
    }
    assert any("empty" in error for error in launcher.validate_launch_spec(spec))


def test_non_array_args_rejected(tmp_path: Path) -> None:
    launcher = _load_module("launch_detached_windows")
    spec = {
        "schema_version": 1,
        "executable": str(Path(sys.executable).resolve()),
        "args": "not-a-list",
        "cwd": str(tmp_path.resolve()),
        "stdin": "DEVNULL",
        "stdout": str(tmp_path / "o.log"),
        "stderr": str(tmp_path / "e.log"),
    }
    assert any("not an array" in error for error in launcher.validate_launch_spec(spec))


def test_relative_executable_rejected(tmp_path: Path) -> None:
    launcher = _load_module("launch_detached_windows")
    spec = {
        "schema_version": 1,
        "executable": "python.exe",
        "args": ["-c", "pass"],
        "cwd": str(tmp_path.resolve()),
        "stdin": "DEVNULL",
        "stdout": str(tmp_path / "o.log"),
        "stderr": str(tmp_path / "e.log"),
    }
    assert any("not absolute" in error for error in launcher.validate_launch_spec(spec))


def test_nonexistent_executable_rejected(tmp_path: Path) -> None:
    launcher = _load_module("launch_detached_windows")
    spec = {
        "schema_version": 1,
        "executable": str(tmp_path / "no-such.exe"),
        "args": ["-c", "pass"],
        "cwd": str(tmp_path.resolve()),
        "stdin": "DEVNULL",
        "stdout": str(tmp_path / "o.log"),
        "stderr": str(tmp_path / "e.log"),
    }
    assert any("does not exist" in error for error in launcher.validate_launch_spec(spec))


def test_nonexistent_cwd_rejected(tmp_path: Path) -> None:
    launcher = _load_module("launch_detached_windows")
    spec = {
        "schema_version": 1,
        "executable": str(Path(sys.executable).resolve()),
        "args": ["-c", "pass"],
        "cwd": str(tmp_path / "no-such-dir"),
        "stdin": "DEVNULL",
        "stdout": str(tmp_path / "o.log"),
        "stderr": str(tmp_path / "e.log"),
    }
    assert any("does not exist" in error for error in launcher.validate_launch_spec(spec))


def test_unicode_space_backslash_quote_args_preserved(tmp_path: Path) -> None:
    data = _launch_probe(tmp_path, TRICKY_ARGS)
    assert data["probe"]["argv"] == TRICKY_ARGS
    assert data["launch_result"]["args"][2:] == TRICKY_ARGS
    assert data["probe"]["cwd"] == str(tmp_path.resolve())
    assert data["probe"]["exit_code"] == 0


def test_popen_kwargs_no_shell_and_flags(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    launcher = _load_module("launch_detached_windows")
    captured = {}

    class FakeProc:
        pid = 424242

    def fake_popen(argv, **kwargs):
        captured["argv"] = argv
        captured["kwargs"] = kwargs
        return FakeProc()

    monkeypatch.setattr(launcher.subprocess, "Popen", fake_popen)
    spec = {
        "schema_version": 1,
        "executable": str(Path(sys.executable).resolve()),
        "args": ["-c", "pass"],
        "cwd": str(tmp_path.resolve()),
        "stdin": "DEVNULL",
        "stdout": str(tmp_path / "o.log"),
        "stderr": str(tmp_path / "e.log"),
        "environment": {"K": "V"},
    }
    spec_path = _write_spec(spec, tmp_path / "spec.json")
    launcher.launch_from_spec(spec_path=spec_path, outdir=tmp_path)
    kwargs = captured["kwargs"]
    assert kwargs["shell"] is False
    assert kwargs["stdin"] is subprocess.DEVNULL
    assert kwargs["creationflags"] & launcher.DETACHED_PROCESS
    assert kwargs["creationflags"] & launcher.CREATE_BREAKAWAY_FROM_JOB
    assert kwargs["env"]["K"] == "V"
    assert captured["argv"][0] == str(Path(sys.executable).resolve())


def test_launcher_source_has_no_string_splitting() -> None:
    source = (DIAG_DIR / "launch_detached_windows.py").read_text(encoding="utf-8")
    assert "shlex" not in source
    assert "cmd.exe" not in source
    assert "shell=True" not in source


def test_launch_result_records_real_argv_and_sha(tmp_path: Path) -> None:
    data = _launch_probe(tmp_path, ["a", "b"])
    launch_result = data["launch_result"]
    expected_sha = hashlib.sha256(data["spec_path"].read_bytes()).hexdigest()
    assert launch_result["spec_sha256"] == expected_sha
    assert launch_result["args"] == [
        str(Path(sys.executable).resolve()),
        str(DIAG_DIR / "detached_argv_probe.py"),
        "a",
        "b",
    ]


def test_runner_spec_shape_file_followed_by_absolute_runner(tmp_path: Path) -> None:
    launcher = _load_module("launch_detached_windows")
    runner = DIAG_DIR / "run-rc3-pid-probe-differential-detached.ps1"
    spec = {
        "schema_version": 1,
        "executable": str(Path(sys.executable).resolve()),
        "args": ["-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(runner)],
        "cwd": str(REPO_ROOT),
        "stdin": "DEVNULL",
        "stdout": str(tmp_path / "o.log"),
        "stderr": str(tmp_path / "e.log"),
    }
    assert launcher.validate_launch_spec(spec) == []
    assert len(spec["args"]) >= 5
    assert spec["args"][3] == "-File"
    assert spec["args"][4] == str(runner) and Path(spec["args"][4]).is_absolute()


def test_invalid_spec_launch_writes_invalid_classification(
    tmp_path: Path,
) -> None:
    launcher = _load_module("launch_detached_windows")
    spec = {
        "schema_version": 1,
        "executable": "relative.exe",
        "args": [],
        "cwd": str(tmp_path / "missing"),
        "stdin": "DEVNULL",
        "stdout": "relative-o.log",
        "stderr": "relative-e.log",
    }
    spec_path = _write_spec(spec, tmp_path / "bad.json")
    record = launcher.launch_from_spec(spec_path=spec_path, outdir=tmp_path)
    assert record["classification"] == "INVALID_LAUNCH_SPEC"
    assert len(record["validation_errors"]) >= 4


def test_launcher_console_output_gbk_compatible(tmp_path: Path) -> None:
    """Console summary must not crash under a GBK console codepage."""
    probe = DIAG_DIR / "detached_argv_probe.py"
    out_file = tmp_path / "probe-out.json"
    spec = {
        "schema_version": 1,
        "executable": str(Path(sys.executable).resolve()),
        "args": [str(probe), "中文参数", "value with spaces"],
        "cwd": str(tmp_path.resolve()),
        "stdin": "DEVNULL",
        "stdout": str(tmp_path / "stdout.log"),
        "stderr": str(tmp_path / "stderr.log"),
        "environment": {"AES_ARGV_PROBE_OUTPUT": str(out_file)},
    }
    spec_path = tmp_path / "spec.json"
    spec_path.write_text(json.dumps(spec, ensure_ascii=False), encoding="utf-8")
    env = dict(os.environ)
    env["PYTHONIOENCODING"] = "gbk"
    result = subprocess.run(
        [
            sys.executable,
            str(DIAG_DIR / "launch_detached_windows.py"),
            "--spec-file",
            str(spec_path),
        ],
        capture_output=True,
        text=True,
        env=env,
        timeout=60,
    )
    assert result.returncode == 0, result.stderr
    assert "LAUNCHED" in result.stdout
    assert "PID=" in result.stdout
