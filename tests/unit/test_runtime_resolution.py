"""S13 §5: packaged project-runtime resolution.

The frozen AES Lab build runs under a product exe; ``sys.executable`` is NOT a
CPython interpreter, so a test executor that rewrites ``python -m pytest`` into
``[sys.executable, -m pytest]`` makes the launcher parse ``-m`` and exit 2.
These tests pin the resolution order and the hard rule: in the frozen build the
product exe is never used as a Python interpreter.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

from aes_api.e3.runtime import ResolvedRuntime, resolve_project_python


def _fake_python(root: Path) -> Path:
    bin_dir = root / ".venv" / "Scripts" if sys.platform == "win32" else root / ".venv" / "bin"
    bin_dir.mkdir(parents=True)
    exe = bin_dir / ("python.exe" if sys.platform == "win32" else "python")
    exe.write_text("#!/usr/bin/env python\n", encoding="utf-8")
    return exe


def test_project_venv_wins(tmp_path: Path) -> None:
    exe = _fake_python(tmp_path)
    result = resolve_project_python(tmp_path)
    assert result.source == "project-venv"
    assert result.executable == str(exe)
    assert result.module_argv("pytest", ["-q"])[0:2] == [str(exe), "-m"]


def test_project_specified_wins(tmp_path: Path) -> None:
    custom = tmp_path / "python-special.exe"
    custom.write_text("x", encoding="utf-8")
    _fake_python(tmp_path)  # project venv also present, but explicit wins
    result = resolve_project_python(tmp_path, project_specified=str(custom))
    assert result.source == "project-specified"
    assert result.executable == str(custom)


def test_configured_runtime(tmp_path: Path) -> None:
    configured = tmp_path / "runtime" / "python.exe"
    configured.parent.mkdir()
    configured.write_text("x", encoding="utf-8")
    result = resolve_project_python(tmp_path, configured_python=str(configured))
    assert result.source == "configured"
    assert result.executable == str(configured)


def test_dev_mode_uses_current_interpreter(tmp_path: Path, monkeypatch) -> None:
    """In dev (non-frozen) the AES backend itself is a real Python."""
    monkeypatch.setattr(sys, "frozen", False, raising=False)
    result = resolve_project_python(tmp_path)
    assert result.source == "configured"
    assert result.executable == sys.executable


def test_frozen_never_uses_product_exe(tmp_path: Path, monkeypatch) -> None:
    """Packaged: the product exe is never treated as a Python interpreter."""
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "executable", str(tmp_path / "aes-lab-launcher.exe"), raising=False)
    result = resolve_project_python(tmp_path)
    assert result.executable != sys.executable
    assert result.source in ("path-probe", "project-venv", "configured")


def test_no_interpreter_raises_actionable(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "executable", str(tmp_path / "aes-lab.exe"), raising=False)
    monkeypatch.setattr("aes_api.e3.runtime.shutil.which", lambda _name: "")

    with pytest.raises(RuntimeError) as exc:
        resolve_project_python(tmp_path)
    assert "未找到可用的项目 Python 解释器" in str(exc.value)
    assert ".venv" in str(exc.value)


def test_resolved_runtime_argv_shapes() -> None:
    rt = ResolvedRuntime("C:\\py\\python.exe", "configured")
    assert rt.module_argv("pytest", ["-q"]) == ["C:\\py\\python.exe", "-m", "pytest", "-q"]
    assert rt.run_argv("-m", ["compileall", "-q", "src", "tests"]) == [
        "C:\\py\\python.exe", "-m", "compileall", "-q", "src", "tests",
    ]
    py = ResolvedRuntime("py", "path-probe")
    assert py.module_argv("pytest", ["-q"]) == ["py", "-3", "-m", "pytest", "-q"]
