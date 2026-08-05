# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller spec for the AES Lab standalone Windows runtime.

Builds a onedir bundle containing:
* `aes.exe` and `aes-lab.exe` console launchers (shared runtime);
* the Python runtime and every runtime dependency (``_internal``);
* runtime resources under ``_internal/resources`` (skills, web assets,
  templates, workflows, fixtures, licenses) resolved by
  ``aes_core.resources``;
* Alembic migrations and data files for all ``aes_*`` packages.
"""

from __future__ import annotations

import os
from pathlib import Path

from PyInstaller.utils.hooks import collect_all

REPO_ROOT = Path(SPECPATH).resolve().parents[1]

# Version override (set by build_release.ps1); keep the default in sync with
# the product version constant in aes_api/version.py.
_package_version = os.environ.get("AES_PACKAGE_VERSION", "1.0.0")

datas: list = []
binaries: list = []
hiddenimports: list = []

FIRST_PARTY_PACKAGES = [
    "aes_core",
    "aes_storage",
    "aes_book",
    "aes_knowledge",
    "aes_experiments",
    "aes_standards",
    "aes_inspector",
    "aes_validator",
    "aes_evaluation",
    "aes_workflows",
    "aes_skills",
    "aes_mcp",
    "aes_adapters",
    "aes_migration",
    "aes_api",
    "aes_cli",
]

THIRD_PARTY_PACKAGES = [
    "alembic",
    "anyio",
    "click",
    "fastapi",
    "httpcore",
    "httpx",
    "jinja2",
    "lancedb",
    "markdown_it",
    "mcp",
    "mdit_py_plugins",
    "multipart",
    "pyarrow",
    "pydantic",
    "pydantic_core",
    "pydantic_settings",
    "python_multipart",
    "rich",
    "shellingham",
    "sniffio",
    "sqlalchemy",
    "starlette",
    "typer",
    "uvicorn",
    "websockets",
    "yaml",
]

for _package in FIRST_PARTY_PACKAGES + THIRD_PARTY_PACKAGES:
    _data, _binaries, _hidden = collect_all(_package)
    datas += _data
    binaries += _binaries
    hiddenimports += _hidden

# The windowed launcher EXE shares this analysis's PYZ; make its entry module
# an explicit dependency so it is never dropped by collect_all reordering.
hiddenimports += ["aes_api.launcher"]

# --- Runtime resources -----------------------------------------------------
# Tree objects are passed to COLLECT directly (they are not (src, dest)
# tuples and must not be fed into Analysis.datas).
resource_trees: list = []
resource_files: list = []

_web_dist = REPO_ROOT / "web" / "dist"
if _web_dist.is_dir():
    resource_trees.append(Tree(str(_web_dist), prefix="resources/web"))

resource_trees.append(Tree(str(REPO_ROOT / "skills"), prefix="resources/skills"))
resource_trees.append(Tree(str(REPO_ROOT / "templates"), prefix="resources/templates"))
resource_trees.append(
    Tree(str(REPO_ROOT / "registry" / "workflows"), prefix="resources/registry/workflows")
)
resource_trees.append(Tree(str(REPO_ROOT / "standards"), prefix="resources/standards"))

_skill_eval_fixture = REPO_ROOT / "tests" / "fixtures" / "skill_eval_dataset.yaml"
if _skill_eval_fixture.exists():
    resource_files.append(
        (str(_skill_eval_fixture), "resources/fixtures/skill_eval_dataset.yaml")
    )

for _notice in ("LICENSE", "NOTICE", "THIRD_PARTY_NOTICES.md"):
    _path = REPO_ROOT / _notice
    if _path.exists():
        resource_files.append((str(_path), "resources/licenses"))

datas += resource_files

# --- Analysis / executables ------------------------------------------------
_pathex = [str(REPO_ROOT / "packages" / pkg / "src") for pkg in (
    "aes-core",
    "aes-storage",
    "aes-book",
    "aes-knowledge",
    "aes-experiments",
    "aes-standards",
    "aes-inspector",
    "aes-validator",
    "aes-evaluation",
    "aes-workflows",
    "aes-skills",
    "aes-mcp",
    "aes-adapters",
    "aes-migration",
    "aes-api",
    "aes-cli",
)]

analysis = Analysis(
    [str(REPO_ROOT / "scripts" / "package" / "standalone_entry.py")],
    pathex=_pathex,
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)

pyz = PYZ(analysis.pure)

# The windowed launcher shares the same runtime bundle (onedir), so its EXE
# only needs its entry script embedded: the module graph (pyz) and every
# binary/data are already provided by the main analysis below.
launcher_analysis = Analysis(
    [str(REPO_ROOT / "scripts" / "package" / "launcher_entry.py")],
    pathex=_pathex,
    binaries=[],
    datas=[],
    hiddenimports=[],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)

exe_aes = EXE(
    pyz,
    analysis.scripts,
    [],
    exclude_binaries=True,
    name="aes",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=True,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)

# The unified double-click entry is the windowed desktop launcher: it starts
# the local backend, opens the browser and keeps running. Building it with
# console=False means double-clicking never flashes a console and never exits
# silently (failures surface as a message box with the log path).
exe_aes_lab = EXE(
    pyz,
    launcher_analysis.scripts,
    [],
    exclude_binaries=True,
    name="aes-lab",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)

# Backward-compatible alias for any existing shortcut that targeted the old
# launcher name; identical code path to aes-lab.exe.
exe_aes_lab_launcher = EXE(
    pyz,
    launcher_analysis.scripts,
    [],
    exclude_binaries=True,
    name="aes-lab-launcher",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)

collect = COLLECT(
    exe_aes,
    exe_aes_lab,
    exe_aes_lab_launcher,
    analysis.binaries,
    analysis.datas,
    *resource_trees,
    strip=False,
    upx=False,
    upx_exclude=[],
    name=f"AES-Lab-{_package_version}-win-x64",
)
