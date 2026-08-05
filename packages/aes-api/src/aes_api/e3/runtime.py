"""Packaged project-runtime resolution (S13 §5).

The packaged AES Lab runs under a frozen exe (`aes-lab-launcher.exe`,
`aes-lab.exe`, `aes.exe`): `sys.executable` is NOT a CPython interpreter, so
rewriting `python -m pytest tests -q` into `[sys.executable, "-m", ...]` makes
the launcher parse `-m` and exit 2. This module resolves a REAL project Python
before AES runs a project test command or a bundled `*.py` agent script.

Resolution order (user-visible):

    项目指定解释器 -> 项目 .venv/Scripts/python.exe
        -> 配置的 Python Runtime -> py/python PATH 探测
        -> 无可用解释器时给出可操作错误

The provenance is persisted (`env_source`) so the UI/report shows where the
interpreter came from: project-specified | project-venv | configured |
path-probe | error.
"""

from __future__ import annotations

import shutil
import sys
from dataclasses import dataclass
from pathlib import Path


@dataclass
class ResolvedRuntime:
    executable: str  # e.g. "C:\\...\\python.exe" or the "py" launcher
    source: str  # project-specified | project-venv | configured | path-probe | error
    note: str = ""

    @property
    def is_py_launcher(self) -> bool:
        name = Path(self.executable).name.lower()
        return self.executable.lower() == "py" or name == "py.exe"

    def module_argv(self, module: str, args: list[str]) -> list[str]:
        """Build an argv that runs ``python -m <module> <args>``."""
        if self.is_py_launcher:
            return ["py", "-3", "-m", module, *args]
        return [self.executable, "-m", module, *args]

    def run_argv(self, program: str, args: list[str] | None = None) -> list[str]:
        """Build an argv that runs ``python <program> <args>`` (a ``-m`` module
        or a script path)."""
        if self.is_py_launcher:
            return ["py", "-3", program, *(args or [])]
        return [self.executable, program, *(args or [])]

    def exec_argv(self, script: str, args: list[str] | None = None) -> list[str]:
        """Build an argv that runs a ``*.py`` script under the resolved Python."""
        if self.is_py_launcher:
            return ["py", "-3", str(script), *(args or [])]
        return [self.executable, str(script), *(args or [])]


def _venv_python(project_dir: Path) -> Path | None:
    candidate = (
        project_dir / ".venv" / "Scripts" / "python.exe"
        if sys.platform == "win32"
        else project_dir / ".venv" / "bin" / "python"
    )
    return candidate if candidate.is_file() else None


def _looks_like_python(path: str) -> bool:
    if not path:
        return False
    name = Path(path).name.lower()
    return name.startswith("python") or name in ("py.exe", "py")


def _path_probe() -> tuple[str, str]:
    """Probe PATH for a usable interpreter: py launcher then python/python3."""
    if sys.platform == "win32":
        py = shutil.which("py")
        if py:
            return "py", "path-probe"
    for name in ("python", "python3"):
        found = shutil.which(name)
        if found:
            return found, "path-probe"
    return "", "error"


def resolve_project_python(
    project_dir: Path,
    *,
    project_specified: str = "",
    configured_python: str = "",
    include_current: bool = True,
) -> ResolvedRuntime:
    """Resolve a real Python interpreter for a project working directory.

    - ``project_specified``: an interpreter path recorded on the project (e.g.
      ``.aes/project.json`` -> ``runtime.python``).
    - ``configured_python``: the product-level "配置的 Python Runtime" setting.
    - ``include_current``: in DEV (non-frozen) the backend runs from a real
      Python (``.venv/Scripts/python.exe``); that interpreter is the implicit
      configured runtime so existing behaviour is unchanged. In the frozen
      build it is NEVER used (``sys.executable`` is the product exe).

    Raises ``RuntimeError`` with an actionable message when nothing is found.
    """
    project_dir = Path(project_dir)

    if project_specified and _looks_like_python(project_specified):
        path = Path(project_specified).expanduser()
        if path.is_file():
            return ResolvedRuntime(str(path), "project-specified")

    venv = _venv_python(project_dir)
    if venv is not None:
        return ResolvedRuntime(str(venv), "project-venv")

    if configured_python:
        path = Path(configured_python).expanduser()
        if path.is_file() and _looks_like_python(str(path)):
            return ResolvedRuntime(str(path), "configured")

    if include_current and not getattr(sys, "frozen", False) and _looks_like_python(
        getattr(sys, "executable", "")
    ):
        return ResolvedRuntime(sys.executable, "configured")

    found, source = _path_probe()
    if found:
        return ResolvedRuntime(found, source)

    raise RuntimeError(
        "未找到可用的项目 Python 解释器。\n"
        "请在项目目录创建虚拟环境（.venv/Scripts/python.exe）并在其中安装项目依赖，\n"
        "或在配置中心指定「Python Runtime」，或确保 py/python 在 PATH 中。"
    )
