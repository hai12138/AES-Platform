"""Evidence artifact collection: atomic, hashed, path-safe (S5)."""

from __future__ import annotations

import hashlib
import mimetypes
import os
import shutil
import uuid
from datetime import datetime
from pathlib import Path

from aes_core.errors import PathSafetyError
from aes_core.paths import resolve_within_root
from aes_experiments.errors import RunnerSecurityError
from aes_experiments.harness.base import RunOutcome, Workspace
from aes_experiments.harness.workspace import WorkspaceProviderImpl
from aes_experiments.model import ArtifactRecord, ArtifactType, ExperimentManifest
from aes_experiments.paths import validate_platform_safe_relative

SENSITIVE_NAME_MARKERS = ("token", "secret", "credential", "password", "apikey", "api_key", ".env")
MAX_ARTIFACT_BYTES = 64 * 1024 * 1024


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _is_sensitive_name(name: str) -> bool:
    lowered = name.lower()
    return any(marker in lowered for marker in SENSITIVE_NAME_MARKERS)


def _guess_mime(path: Path) -> str:
    guessed, _ = mimetypes.guess_type(path.name)
    return guessed or "application/octet-stream"


class ArtifactCollector:
    """Copies run outputs into the workspace artifacts dir with integrity data."""

    def __init__(
        self,
        workspace_provider: WorkspaceProviderImpl,
        *,
        max_bytes: int = MAX_ARTIFACT_BYTES,
        artifacts_root: Path | None = None,
    ) -> None:
        self.workspace_provider = workspace_provider
        self.max_bytes = max_bytes
        self.artifacts_root = artifacts_root

    def collect(
        self,
        manifest: ExperimentManifest,
        workspace: Workspace,
        run_id: str,
        outcome: RunOutcome,
        metrics_file: str | None = None,
    ) -> list[ArtifactRecord]:
        records: list[ArtifactRecord] = []
        candidates: list[tuple[str, ArtifactType, str]] = []
        if outcome.stdout_path:
            candidates.append((outcome.stdout_path, ArtifactType.STDOUT, "process"))
        if outcome.stderr_path:
            candidates.append((outcome.stderr_path, ArtifactType.STDERR, "process"))
        if metrics_file:
            candidates.append((metrics_file, ArtifactType.METRICS, "metric-collector"))
        for expected in manifest.expected_artifacts:
            candidates.append((expected, ArtifactType.CUSTOM, "manifest"))

        seen: set[str] = set()
        for source, artifact_type, producer in candidates:
            if not source:
                continue
            try:
                source_path = self.workspace_provider.resolve_inside(workspace, source)
            except RunnerSecurityError:
                continue
            if not source_path.is_file():
                continue
            size = source_path.stat().st_size
            if size > self.max_bytes:
                continue
            artifact_id = f"ART-{uuid.uuid4().hex[:16]}"
            if not validate_platform_safe_relative(source_path.name):
                continue
            if self.artifacts_root is not None:
                target_dir = resolve_within_root(self.artifacts_root, run_id)
                target_dir.mkdir(parents=True, exist_ok=True)
                target = resolve_within_root(
                    target_dir, f"{artifact_id}-{source_path.name}"
                )
            else:
                target = resolve_within_root(
                    workspace.artifacts_dir, f"{artifact_id}-{source_path.name}"
                )
            self._atomic_copy(source_path, target)
            records.append(
                ArtifactRecord(
                    artifact_id=artifact_id,
                    run_id=run_id,
                    artifact_type=artifact_type,
                    filename=source_path.name,
                    mime=_guess_mime(source_path),
                    size=size,
                    sha256=_sha256_file(target),
                    generated_at=datetime.now().astimezone().replace(tzinfo=None),
                    producer=producer,
                    sensitive=_is_sensitive_name(source_path.name),
                    retention="stage",
                    local_path=str(target),
                    complete=True,
                )
            )
            seen.add(artifact_id)
        return records

    def _atomic_copy(self, source: Path, target: Path) -> None:
        temp = target.with_suffix(target.suffix + ".tmp")
        try:
            shutil.copyfile(source, temp)
            os.replace(temp, target)
        except OSError as exc:
            temp.unlink(missing_ok=True)
            raise RunnerSecurityError(
                f"artifact write failed: {exc}",
                details={"target": str(target)},
                cause=exc,
            ) from exc
