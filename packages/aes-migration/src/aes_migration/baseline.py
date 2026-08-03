"""Existing project baseline capture (S12 §13)."""

from __future__ import annotations

import hashlib
import os
import platform
import subprocess
import sys
import uuid
from pathlib import Path
from typing import Any

from aes_evaluation.dataset import load_dataset
from aes_evaluation.util import project_fingerprint
from aes_migration.enums import ProjectType
from aes_migration.model import ProjectBaseline
from aes_migration.storage.repository import MigrationRepository


def _new_id(prefix: str) -> str:
    return f"{prefix}-" + uuid.uuid4().hex[:12].upper()


IGNORED_DIRS = {".git", ".venv", "__pycache__", ".pytest_cache", "node_modules"}


def snapshot_hashes(root: Path) -> dict[str, str]:
    """File snapshot baseline for non-git projects."""
    manifest: dict[str, str] = {}
    for path in sorted(root.rglob("*")):
        if not path.is_file():
            continue
        if any(part in IGNORED_DIRS for part in path.parts):
            continue
        rel = str(path.relative_to(root)).replace("\\", "/")
        digest = hashlib.sha256()
        with path.open("rb") as handle:
            for chunk in iter(lambda: handle.read(65536), b""):
                digest.update(chunk)
        manifest[rel] = digest.hexdigest()
    return manifest


def git_status(root: Path) -> dict[str, Any]:
    """Return (is_git, clean, commit_sha, dirty_files) via argv-only git calls."""
    try:
        result = subprocess.run(
            ["git", "-C", str(root), "rev-parse", "--is-inside-work-tree"],
            capture_output=True,
            text=True, encoding="utf-8", errors="replace",
            timeout=15,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return {"is_git": False, "clean": False, "commit": "", "dirty": []}
    if result.returncode != 0:
        return {"is_git": False, "clean": False, "commit": "", "dirty": []}
    commit = subprocess.run(
        ["git", "-C", str(root), "rev-parse", "HEAD"],
        capture_output=True,
        text=True, encoding="utf-8", errors="replace",
        timeout=15,
        check=False,
    ).stdout.strip()
    status = subprocess.run(
        ["git", "-C", str(root), "status", "--porcelain"],
        capture_output=True,
        text=True, encoding="utf-8", errors="replace",
        timeout=15,
        check=False,
    ).stdout.strip()
    dirty = [line for line in status.splitlines() if line.strip()]
    return {"is_git": True, "clean": not dirty, "commit": commit, "dirty": dirty}


class BaselineService:
    """Capture an immutable baseline: scan + audit + runtime + fingerprints."""

    def __init__(
        self,
        repository: MigrationRepository,
        *,
        inspector: Any,
        audit_service: Any,
        evaluation_service: Any,
        dataset: Any,
    ) -> None:
        self.repository = repository
        self.inspector = inspector
        self.audit_service = audit_service
        self.evaluation_service = evaluation_service
        self.dataset = dataset

    def capture(
        self,
        *,
        project_path: str | Path,
        project_id: str = "",
        project_type: str = ProjectType.EXISTING_PROJECT.value,
        profiles: list[str] | None = None,
        standard_release: str = "",
        test_commands: list[list[str]] | None = None,
        known_failures: list[str] | None = None,
        allow_dirty: bool = False,
        run_runtime: bool = True,
        runtime_approval_id: str = "",
    ) -> dict[str, Any]:
        root = Path(project_path).expanduser().resolve()
        if not root.exists():
            raise ValueError(f"project path does not exist: {root}")
        project_id = project_id or root.name
        git = git_status(root)
        if not git["clean"] and not allow_dirty:
            return {
                "baseline_id": _new_id("BL"),
                "project_id": project_id,
                "project_path": str(root),
                "blocked": True,
                "reason": "workspace is not clean",
                "dirty_files": git["dirty"],
                "options": ["commit", "stash", "patch", "temporary-baseline", "cancel"],
            }
        scan = self.inspector.inspect(root, declared_project_id=project_id)
        audit = self.audit_service.audit(
            root=root,
            project_id=project_id,
            user_release=standard_release,
            user_profiles=profiles,
        )
        fingerprint = project_fingerprint(root)
        environment = hashlib.sha256(
            f"{platform.system()}|{platform.machine()}|{sys.version}".encode("utf-8")
        ).hexdigest()[:16]
        baseline = ProjectBaseline(
            baseline_id=_new_id("BL"),
            project_id=project_id,
            project_path=str(root),
            project_type=project_type,
            git_clean=git["clean"],
            git_commit=git["commit"],
            project_fingerprint=fingerprint,
            environment_fingerprint=environment,
            standard_snapshot=str(audit.get("snapshot_id", "")),
            profiles=list(profiles or []),
            audit_id=str(audit.get("audit_id", "")),
            test_commands=[" ".join(cmd) for cmd in (test_commands or [])],
            known_failures=list(known_failures or []),
            dirty_files=git["dirty"],
            is_git=git["is_git"],
            snapshot_baseline={} if git["is_git"] else snapshot_hashes(root),
            runtime_blocked=not run_runtime,
        )
        if run_runtime:
            plan = self.evaluation_service.plan(
                project_path=root,
                project_id=project_id,
                dataset=self.dataset,
                adapter_id="fixture",
            )
            approval = self.evaluation_service.approve(
                plan["approval_id"], reason="baseline runtime evaluation"
            )
            run = self.evaluation_service.run(
                project_path=root,
                project_id=project_id,
                dataset=self.dataset,
                approval_id=plan["approval_id"],
                adapter_id="fixture",
                enable_semantic_review=False,
            )
            baseline.evaluation_run_id = str(run.get("evaluation_run_id", ""))
        payload = baseline.to_dict()
        payload["scan"] = scan
        payload["audit"] = audit
        payload["blocked"] = False
        self.repository.save_baseline(payload)
        return payload

    def combined_assurance(self, baseline: dict[str, Any]) -> dict[str, Any]:
        from aes_evaluation.reports import render_assurance

        audit = baseline.get("audit", {})
        evaluation = None
        run_id = baseline.get("evaluation_run_id")
        if run_id:
            evaluation = self.evaluation_service.repository.get_run(run_id)
        return {
            "baseline_id": baseline["baseline_id"],
            "audit_id": baseline.get("audit_id"),
            "evaluation_run_id": run_id,
            "markdown": render_assurance(audit, evaluation or {}, format="markdown")
            if evaluation
            else "runtime evaluation not executed",
        }
