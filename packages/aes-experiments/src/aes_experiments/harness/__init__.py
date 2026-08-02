"""Experiment Harness: safe, reproducible execution (S5)."""

from aes_experiments.harness.approval import ApprovalProvider, ScopedApprovalProvider
from aes_experiments.harness.artifacts import ArtifactCollector
from aes_experiments.harness.base import (
    ApprovalProvider as BaseApprovalProvider,
    ArtifactCollector as BaseArtifactCollector,
    CleanupHandler,
    EnvironmentProvider,
    ExperimentRunner,
    GateEvaluator,
    MetricCollector,
    ResourceLimiter,
    WorkspaceProvider,
)
from aes_experiments.harness.environment import LocalEnvironmentProvider
from aes_experiments.harness.gates import DeterministicGateEvaluator
from aes_experiments.harness.harness import ExperimentHarness, HarnessPlan
from aes_experiments.harness.metrics import JsonMetricCollector
from aes_experiments.harness.process import ProcessRunner, RunOutcome
from aes_experiments.harness.runners import (
    ProcessExperimentRunner,
    RegistrationOnlyRunner,
    ShellExperimentRunner,
)
from aes_experiments.harness.workspace import Workspace, WorkspaceProviderImpl

__all__ = [
    "ApprovalProvider",
    "ArtifactCollector",
    "BaseApprovalProvider",
    "BaseArtifactCollector",
    "CleanupHandler",
    "DeterministicGateEvaluator",
    "EnvironmentProvider",
    "ExperimentHarness",
    "ExperimentRunner",
    "GateEvaluator",
    "HarnessPlan",
    "JsonMetricCollector",
    "LocalEnvironmentProvider",
    "MetricCollector",
    "ProcessExperimentRunner",
    "ProcessRunner",
    "RegistrationOnlyRunner",
    "ResourceLimiter",
    "RunOutcome",
    "ScopedApprovalProvider",
    "ShellExperimentRunner",
    "Workspace",
    "WorkspaceProvider",
    "WorkspaceProviderImpl",
]
