"""Cross-platform tests: reserved names, path normalization, argv safety."""

from __future__ import annotations

from pathlib import Path

import pytest

from aes_experiments.harness.process import ProcessRunner
from aes_experiments.errors import RunnerSecurityError
from aes_experiments.paths import validate_platform_safe_relative


def test_windows_reserved_names_rejected() -> None:
    for name in ("CON", "PRN", "AUX", "NUL", "COM1", "LPT9"):
        assert not validate_platform_safe_relative(f"{name}/file.txt")
        assert not validate_platform_safe_relative(f"dir/{name}.txt")


def test_traversal_rejected_in_all_forms() -> None:
    assert not validate_platform_safe_relative("../escape")
    assert not validate_platform_safe_relative("..\\escape")
    assert not validate_platform_safe_relative("/abs/path")
    assert not validate_platform_safe_relative("C:/abs/path")


def test_argv_normalization_rejects_absolute_executable_outside(tmp_path: Path) -> None:
    runner = ProcessRunner()
    outside = tmp_path.parent / "tool.py"
    with pytest.raises(RunnerSecurityError):
        runner.validate_argv([str(outside)], tmp_path)


def test_relative_workspace_executable_accepted(tmp_path: Path) -> None:
    runner = ProcessRunner()
    (tmp_path / "bin").mkdir()
    (tmp_path / "bin" / "tool.py").write_text("print('x')", encoding="utf-8")
    runner.validate_argv(["bin/tool.py"], tmp_path)
