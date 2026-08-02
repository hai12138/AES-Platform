"""S9 safe subprocess execution tests."""

from __future__ import annotations

import os
import sys
from pathlib import Path

from aes_evaluation.runtime.process import safe_run, terminate_process_tree


def test_safe_run_basic(tmp_path: Path) -> None:
    result = safe_run([sys.executable, "-c", "print('hi')"], cwd=tmp_path)
    assert result.exit_code == 0
    assert "hi" in result.stdout
    assert result.timed_out is False


def test_safe_run_captures_stderr(tmp_path: Path) -> None:
    result = safe_run(
        [sys.executable, "-c", "import sys; print('err', file=sys.stderr)"],
        cwd=tmp_path,
    )
    assert "err" in result.stderr


def test_safe_run_timeout_terminates(tmp_path: Path) -> None:
    result = safe_run(
        [sys.executable, "-c", "import time; time.sleep(30)"],
        cwd=tmp_path,
        timeout_seconds=1,
    )
    assert result.timed_out is True


def test_safe_run_output_limited(tmp_path: Path) -> None:
    result = safe_run(
        [sys.executable, "-c", "print('x' * 100000)"],
        cwd=tmp_path,
        max_output_bytes=1000,
    )
    assert "truncated" in result.stdout


def test_safe_run_input_forwarded(tmp_path: Path) -> None:
    result = safe_run(
        [sys.executable, "-c", "import sys; print(sys.stdin.read())"],
        cwd=tmp_path,
        input_text="hello-input",
    )
    assert "hello-input" in result.stdout


def test_safe_run_rejects_non_string_argv(tmp_path: Path) -> None:
    from aes_evaluation.errors import EnvironmentBlockedError

    try:
        safe_run([1, 2], cwd=tmp_path)
        raise AssertionError("expected EnvironmentBlockedError")
    except EnvironmentBlockedError:
        pass


def test_terminate_process_tree_is_idempotent() -> None:
    terminate_process_tree(999999)  # nonexistent pid; must not raise
