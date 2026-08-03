"""Git worktree isolation for migrations (S12 §20)."""

from __future__ import annotations

import shutil
import subprocess
import uuid
from pathlib import Path
from typing import Any

from aes_migration.storage.repository import MigrationRepository


def _new_id(prefix: str) -> str:
    return f"{prefix}-" + uuid.uuid4().hex[:12].upper()


class GitWorktreeManager:
    """Create/inspect/cleanup isolated migration worktrees (argv-only)."""

    def __init__(self, repository: MigrationRepository, *, controlled_root: str | Path) -> None:
        self.repository = repository
        self.controlled_root = Path(controlled_root).expanduser().resolve()
        self.controlled_root.mkdir(parents=True, exist_ok=True)

    def _git(self, root: Path, *args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            ["git", "-C", str(root), *args],
            capture_output=True,
            text=True, encoding="utf-8", errors="replace",
            timeout=120,
            check=False,
        )

    def create(self, *, repo_root: str | Path, migration_plan_id: str) -> dict[str, Any]:
        repo = Path(repo_root).expanduser().resolve()
        if not (repo / ".git").exists() and not (repo / ".git").is_dir():
            return self._create_copy(repo, migration_plan_id)
        branch = f"aes-migration-{migration_plan_id.lower()[:16]}"
        worktree_path = self.controlled_root / f"{migration_plan_id.lower()[:20]}-wt"
        if worktree_path.exists():
            raise ValueError(f"worktree path already exists: {worktree_path}")
        if self.controlled_root not in worktree_path.parents:
            raise ValueError("worktree path escapes the controlled root")
        check = self._git(repo, "status", "--porcelain")
        if check.stdout.strip():
            raise ValueError("refusing to create migration worktree over a dirty main workspace")
        add = self._git(repo, "worktree", "add", "-b", branch, str(worktree_path))
        if add.returncode != 0:
            raise ValueError(f"worktree add failed: {add.stderr.strip()}")
        worktree = {
            "worktree_id": _new_id("WT"),
            "migration_plan_id": migration_plan_id,
            "branch": branch,
            "path": str(worktree_path),
            "status": "ACTIVE",
        }
        self.repository.save_worktree(worktree)
        return worktree

    def _create_copy(self, repo: Path, migration_plan_id: str) -> dict[str, Any]:
        target = self.controlled_root / f"{migration_plan_id.lower()[:20]}-copy"
        if target.exists():
            raise ValueError(f"copy path already exists: {target}")
        shutil.copytree(repo, target, ignore=shutil.ignore_patterns(".git", ".venv", "__pycache__"))
        worktree = {
            "worktree_id": _new_id("WT"),
            "migration_plan_id": migration_plan_id,
            "branch": "(file-snapshot)",
            "path": str(target),
            "status": "ACTIVE",
        }
        self.repository.save_worktree(worktree)
        return worktree

    def list(self, migration_plan_id: str = "") -> list[dict[str, Any]]:
        return self.repository.list_worktrees(migration_plan_id)

    def inspect(self, worktree_id: str) -> dict[str, Any]:
        for worktree in self.repository.list_worktrees():
            if worktree["worktree_id"] == worktree_id:
                path = Path(worktree["path"])
                status = self._git(path, "status", "--porcelain") if (path / ".git").exists() else None
                return {
                    **worktree,
                    "uncommitted": bool(status.stdout.strip()) if status else False,
                }
        raise ValueError(f"unknown worktree {worktree_id}")

    def cleanup(self, worktree_id: str, *, approved: bool) -> dict[str, Any]:
        if not approved:
            return {"cleaned": False, "status": "BLOCKED", "reason": "approval required"}
        worktree = self.inspect(worktree_id)
        path = Path(worktree["path"])
        if worktree.get("uncommitted"):
            return {
                "cleaned": False,
                "status": "BLOCKED",
                "reason": "worktree has uncommitted changes; resolve or commit first",
            }
        if (path / ".git").exists():
            self._git(path, "add", "-A")
            self._git(path, "commit", "-m", f"aes worktree cleanup {worktree_id}", "--allow-empty")
            repo_root = self._git(path, "rev-parse", "--git-common-dir")
            main_repo = Path(repo_root.stdout.strip()).parent.parent
            remove = self._git(main_repo, "worktree", "remove", "--force", str(path))
            if remove.returncode != 0:
                return {"cleaned": False, "status": "FAILED", "reason": remove.stderr.strip()}
        else:
            shutil.rmtree(path, ignore_errors=True)
        worktree["status"] = "REMOVED"
        return {"cleaned": True, "status": "REMOVED", "worktree_id": worktree_id}
