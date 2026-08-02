"""Unit tests: process runner security (argv, timeout, redaction)."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

from aes_experiments.errors import RunnerSecurityError
from aes_experiments.harness.process import ProcessRunner, redact_argv


def test_shell_metacharacters_rejected(tmp_path: Path) -> None:
    runner = ProcessRunner()
    with pytest.raises(RunnerSecurityError):
        runner.validate_argv(["python", "$(echo pwned)"], tmp_path)
    with pytest.raises(RunnerSecurityError):
        runner.validate_argv(["python", "`cat /etc/passwd`"], tmp_path)
    with pytest.raises(RunnerSecurityError):
        runner.validate_argv(["bash", "-c", "echo hi"], tmp_path)


def test_non_allowlisted_executable_rejected(tmp_path: Path) -> None:
    runner = ProcessRunner()
    with pytest.raises(RunnerSecurityError):
        runner.validate_argv(["not-a-real-tool", "x"], tmp_path)


def test_workspace_executable_allowed(tmp_path: Path) -> None:
    runner = ProcessRunner()
    (tmp_path / "tool.py").write_text("print('x')", encoding="utf-8")
    runner.validate_argv([str(tmp_path / "tool.py")], tmp_path)


def test_redaction_hides_sensitive_values() -> None:
    redacted = redact_argv(["python", "run.py", "--token=abc123", "--api-key", "secret1"])
    assert "abc123" not in " ".join(redacted)
    assert "secret1" not in " ".join(redacted)
    assert redacted == ["python", "run.py", "--token=[redacted]", "--api-key", "[redacted]"]


def test_successful_run_captures_output(tmp_path: Path) -> None:
    runner = ProcessRunner()
    stdout = tmp_path / "out.log"
    stderr = tmp_path / "err.log"
    outcome = runner.run(
        [sys.executable, "-c", "print('hello')"],
        cwd=tmp_path,
        timeout=30,
        stdout_path=stdout,
        stderr_path=stderr,
    )
    assert outcome.exit_code == 0
    assert outcome.completed is True
    assert "hello" in stdout.read_text(encoding="utf-8")


def test_timeout_kills_process(tmp_path: Path) -> None:
    runner = ProcessRunner(default_timeout=2)
    outcome = runner.run(
        [sys.executable, "-c", "import time; time.sleep(30)"],
        cwd=tmp_path,
        timeout=2,
    )
    assert outcome.timed_out is True
    assert outcome.completed is False


def test_nonzero_exit_reported(tmp_path: Path) -> None:
    runner = ProcessRunner()
    outcome = runner.run(
        [sys.executable, "-c", "raise SystemExit(7)"],
        cwd=tmp_path,
        timeout=30,
    )
    assert outcome.exit_code == 7
    assert outcome.completed is False
