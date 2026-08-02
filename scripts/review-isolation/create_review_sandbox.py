"""Create a read-only isolated review sandbox from the main workspace.

Usage:
    python scripts/review-isolation/create_review_sandbox.py --repo-root <root>

The script copies tracked project files (excluding volatile/generated
directories), stores a hash baseline of the main workspace inside the sandbox,
and prints the sandbox path to stdout. The reviewer may only read the sandbox.
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
import shutil
import stat
import subprocess
import tarfile
import sys
import tempfile
from pathlib import Path

IGNORED_DIRS = {
    ".git",
    ".venv",
    "__pycache__",
    ".pytest_cache",
    ".ruff_cache",
    ".mypy_cache",
    "node_modules",
    "dist",
    "build",
}
IGNORED_SUFFIXES = {".pyc", ".pyo"}


def _iter_files(root: Path):
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in IGNORED_DIRS]
        for name in filenames:
            if any(name.endswith(suffix) for suffix in IGNORED_SUFFIXES):
                continue
            path = Path(dirpath) / name
            yield path.relative_to(root), path


def workspace_baseline(root: Path) -> dict[str, str]:
    """Map of relative path -> sha256 for every tracked project file."""
    manifest: dict[str, str] = {}
    for rel, path in sorted(_iter_files(root), key=lambda item: str(item[0])):
        digest = hashlib.sha256()
        with path.open("rb") as handle:
            for chunk in iter(lambda: handle.read(65536), b""):
                digest.update(chunk)
        manifest[str(rel).replace("\\", "/")] = digest.hexdigest()
    return manifest


def _make_readonly(path: Path) -> None:
    """Best-effort read-only marking; not a security boundary by itself."""
    try:
        mode = path.stat().st_mode
        os.chmod(path, mode & ~(stat.S_IWUSR | stat.S_IWGRP | stat.S_IWOTH))
        if os.name == "nt":
            os.chmod(path, stat.S_IREAD)
    except OSError:
        pass


def create_sandbox(
    repo_root: Path,
    sandbox_root: Path | None = None,
    *,
    readonly: bool = True,
    commit: str | None = None,
) -> Path:
    """Copy the workspace into an isolated sandbox and record the baseline."""
    repo_root = repo_root.resolve()
    if sandbox_root is None:
        sandbox_root = Path(tempfile.mkdtemp(prefix="aes-review-"))
    else:
        sandbox_root = sandbox_root.resolve()
        sandbox_root.mkdir(parents=True, exist_ok=True)
    if repo_root == sandbox_root:
        raise ValueError("sandbox root must differ from the workspace root")

    baseline = workspace_baseline(repo_root)
    if commit:
        proc = subprocess.run(
            ["git", "-C", str(repo_root), "archive", "--format=tar", commit],
            capture_output=True,
            check=False,
            timeout=300,
        )
        if proc.returncode != 0:
            raise RuntimeError(f"git archive {commit} failed: {proc.stderr.decode(errors='replace')[-500:]}")
        with tarfile.open(fileobj=io.BytesIO(proc.stdout), mode="r:") as tar:
            tar.extractall(sandbox_root, filter="data")
    else:
        for rel, source in sorted(_iter_files(repo_root), key=lambda item: str(item[0])):
            target = sandbox_root / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            if source.is_dir():
                shutil.copytree(source, target, dirs_exist_ok=True)
            else:
                shutil.copy2(source, target)

    baseline_path = sandbox_root / "main_workspace_baseline.json"
    baseline_path.write_text(
        json.dumps({"repo_root": str(repo_root), "files": baseline}, sort_keys=True, indent=2),
        encoding="utf-8",
    )
    if readonly:
        for rel, _source in sorted(_iter_files(repo_root), key=lambda item: str(item[0])):
            _make_readonly(sandbox_root / rel)
    return sandbox_root


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo-root", type=Path, required=True)
    parser.add_argument("--sandbox-root", type=Path, default=None)
    parser.add_argument("--commit", type=str, default=None, help="build the copy from this git commit")
    parser.add_argument(
        "--no-readonly",
        action="store_true",
        help="do not mark sandbox files read-only (tests/CI where cleanup matters)",
    )
    args = parser.parse_args(argv)
    sandbox = create_sandbox(
        args.repo_root,
        args.sandbox_root,
        readonly=not args.no_readonly,
        commit=args.commit,
    )
    print(sandbox)
    return 0


if __name__ == "__main__":
    sys.exit(main())
