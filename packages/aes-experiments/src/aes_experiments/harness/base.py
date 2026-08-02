"""Formal Harness interfaces (S5)."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Protocol

from aes_experiments.model import (
    ApprovalRecord,
    ArtifactRecord,
    EnvironmentFingerprint,
    ExperimentManifest,
    ExperimentRun,
    GateResult,
    MetricResult,
)


@dataclass(frozen=True)
class Workspace:
    workspace_id: str
    root: Any                     # pathlib.Path
    artifacts_dir: Any            # pathlib.Path


class WorkspaceProvider(Protocol):
    def provision(self, manifest: ExperimentManifest, run_id: str) -> Workspace: ...
    def release(self, workspace: Workspace) -> None: ...


class EnvironmentProvider(Protocol):
    def prepare(self, manifest: ExperimentManifest, workspace: Workspace) -> EnvironmentFingerprint: ...


class ResourceLimiter(Protocol):
    def capabilities(self) -> dict[str, bool]:
        """Which OS-level resource limits are actually enforceable here."""

    def check(self, manifest: ExperimentManifest) -> None:
        """Raise when limits cannot be enforced for the manifest policy."""


@dataclass(frozen=True)
class RunOutcome:
    exit_code: int | None
    completed: bool
    timed_out: bool
    interrupted: bool
    stdout_path: str | None = None
    stderr_path: str | None = None
    error: str | None = None
    resource_usage: dict[str, Any] = field(default_factory=dict)


class ExperimentRunner(ABC):
    """Runs one experiment manifest in a prepared workspace."""

    runner_id: str = "base"
    runner_version: str = "0.1.0"

    @abstractmethod
    def can_run(self, manifest: ExperimentManifest) -> bool: ...

    @abstractmethod
    def run(self, manifest: ExperimentManifest, workspace: Workspace) -> RunOutcome: ...


class MetricCollector(Protocol):
    def collect(
        self,
        manifest: ExperimentManifest,
        workspace: Workspace,
        outcome: RunOutcome,
    ) -> list[MetricResult]: ...


class GateEvaluator(Protocol):
    def evaluate(
        self,
        manifest: ExperimentManifest,
        metrics: list[MetricResult],
        outcome: RunOutcome,
    ) -> list[GateResult]: ...


class ArtifactCollector(Protocol):
    def collect(
        self,
        manifest: ExperimentManifest,
        workspace: Workspace,
        run_id: str,
        outcome: RunOutcome,
        metrics_file: str | None,
    ) -> list[ArtifactRecord]: ...


class CleanupHandler(Protocol):
    def cleanup(self, workspace: Workspace) -> None: ...


class ApprovalProvider(Protocol):
    def ensure(
        self,
        manifest: ExperimentManifest,
        approvals: list[ApprovalRecord],
        operation: str,
        scope: str,
    ) -> None:
        """Raise when no active approval covers the operation."""
