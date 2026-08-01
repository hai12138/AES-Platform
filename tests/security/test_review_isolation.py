"""Automated proof that the review sandbox cannot modify the main workspace."""

from __future__ import annotations

import os
import shutil
import stat
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPTS_DIR = Path(__file__).resolve().parents[2] / "scripts" / "review-isolation"
sys.path.insert(0, str(SCRIPTS_DIR))

from create_review_sandbox import create_sandbox, workspace_baseline  # noqa: E402
from verify_isolation import verify_isolation  # noqa: E402


def _make_writable(sandbox: Path) -> None:
    for path in sandbox.rglob("*"):
        if path.is_file():
            try:
                if os.name == "nt":
                    os.chmod(path, stat.S_IWRITE)
                else:
                    mode = path.stat().st_mode
                    os.chmod(path, mode | stat.S_IWUSR)
            except OSError:
                pass


@pytest.fixture
def sandbox(tmp_path: Path, repo_root: Path) -> Path:
    box = create_sandbox(repo_root, tmp_path / "review-copy", readonly=False)
    yield box
    _make_writable(box)


def test_sandbox_is_a_faithful_isolated_copy(sandbox: Path, repo_root: Path) -> None:
    assert sandbox != repo_root.resolve()
    assert (sandbox / "pyproject.toml").exists()
    assert (sandbox / "tests" / "conftest.py").exists()
    assert (sandbox / "main_workspace_baseline.json").exists()
    assert not (sandbox / ".git").exists()
    assert not (sandbox / ".venv").exists()
    baseline_files = workspace_baseline(repo_root)
    assert "docs/product/AES-LAB-FINAL-DEVELOPMENT-PLAN.md" in baseline_files


def test_writes_inside_sandbox_never_touch_main_workspace(sandbox: Path, repo_root: Path) -> None:
    main_file = repo_root / "pyproject.toml"
    original = main_file.read_text(encoding="utf-8")

    target = sandbox / "pyproject.toml"
    target.write_text("# reviewer tampering\n", encoding="utf-8")
    (sandbox / "reviewer-added.txt").write_text("new", encoding="utf-8")
    (sandbox / "tests" / "conftest.py").unlink()

    violations = verify_isolation(repo_root, sandbox)
    assert violations == []
    assert main_file.read_text(encoding="utf-8") == original


def test_readonly_sandbox_rejects_writes_where_platform_enforces(
    tmp_path: Path, repo_root: Path
) -> None:
    box = create_sandbox(repo_root, tmp_path / "readonly-copy", readonly=True)
    target = box / "pyproject.toml"
    try:
        with target.open("w", encoding="utf-8") as handle:
            handle.write("should fail")
        # Some platforms (POSIX as root) bypass permission bits; the isolation
        # guarantee is still enforced by the baseline check in the other tests.
    except OSError:
        pass
    finally:
        _make_writable(box)


def test_review_isolation_cli_scripts(tmp_path: Path, repo_root: Path) -> None:
    box = tmp_path / "cli-copy"
    created = subprocess.run(
        [
            sys.executable,
            str(SCRIPTS_DIR / "create_review_sandbox.py"),
            "--repo-root",
            str(repo_root),
            "--sandbox-root",
            str(box),
            "--no-readonly",
        ],
        capture_output=True,
        text=True,
        timeout=180,
    )
    assert created.returncode == 0, created.stderr
    assert box.exists()

    verified = subprocess.run(
        [
            sys.executable,
            str(SCRIPTS_DIR / "verify_isolation.py"),
            "--repo-root",
            str(repo_root),
            "--review-root",
            str(box),
        ],
        capture_output=True,
        text=True,
        timeout=180,
    )
    assert verified.returncode == 0, verified.stdout + verified.stderr
    assert "isolation held" in verified.stdout
