"""Workspace provisioning with path-safety enforcement (S5)."""

from __future__ import annotations

import shutil
import uuid
from pathlib import Path

from aes_core.errors import ErrorCode, PathSafetyError
from aes_core.paths import resolve_within_root
from aes_experiments.errors import RunnerSecurityError
from aes_experiments.harness.base import Workspace
from aes_experiments.model import ExperimentManifest


class WorkspaceProviderImpl:
    """Creates isolated run workspaces under a controlled experiments root."""

    def __init__(self, experiments_root: str | Path) -> None:
        self.root = Path(experiments_root).expanduser().resolve()
        self.root.mkdir(parents=True, exist_ok=True)

    def provision(self, manifest: ExperimentManifest, run_id: str) -> Workspace:
        workspace_id = f"ws-{uuid.uuid4().hex[:12]}"
        workspace_root = resolve_within_root(self.root, workspace_id)
        try:
            workspace_root.mkdir(parents=True, exist_ok=False)
        except FileExistsError as exc:
            raise RunnerSecurityError(
                f"workspace {workspace_id} already exists",
                details={"workspace": str(workspace_root)},
            ) from exc
        artifacts_dir = resolve_within_root(workspace_root, "artifacts")
        artifacts_dir.mkdir(parents=True, exist_ok=False)
        return Workspace(
            workspace_id=workspace_id,
            root=workspace_root,
            artifacts_dir=artifacts_dir,
        )

    def release(self, workspace: Workspace) -> None:
        try:
            resolved = resolve_within_root(self.root, workspace.root, must_exist=True)
        except PathSafetyError:
            return
        if resolved == self.root:
            return
        shutil.rmtree(resolved, ignore_errors=True)

    def resolve_inside(self, workspace: Workspace, relative: str | Path) -> Path:
        try:
            return resolve_within_root(workspace.root, relative)
        except PathSafetyError as exc:
            raise RunnerSecurityError(
                f"path escape rejected: {relative}",
                details={"workspace": str(workspace.root), "path": str(relative)},
                cause=exc,
            ) from exc
