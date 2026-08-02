"""Unit tests: artifact collection, hashing, sensitivity and path safety."""

from __future__ import annotations

import hashlib
from pathlib import Path

import pytest

from aes_experiments.errors import RunnerSecurityError
from aes_experiments.harness.artifacts import ArtifactCollector
from aes_experiments.harness.base import RunOutcome, Workspace
from aes_experiments.harness.workspace import WorkspaceProviderImpl
from aes_experiments.model import ExperimentManifest, GateDefinition, GateType


def _manifest() -> ExperimentManifest:
    return ExperimentManifest(
        experiment_id="EXP-aab-4-1",
        version=1,
        title="t",
        description="",
        chapter="c",
        source_snapshot_id="s",
        source_path="p",
        acceptance_gates=[GateDefinition(gate_id="g", description="d", gate_type=GateType.BOOLEAN)],
    )


def test_artifacts_hashed_and_marked(tmp_path: Path) -> None:
    provider = WorkspaceProviderImpl(tmp_path / "root")
    workspace = provider.provision(_manifest(), "run-1")
    (workspace.root / "stdout.log").write_bytes(b"hello\n")
    (workspace.root / "stderr.log").write_text("", encoding="utf-8")
    collector = ArtifactCollector(provider)
    outcome = RunOutcome(
        exit_code=0,
        completed=True,
        timed_out=False,
        interrupted=False,
        stdout_path=str(workspace.root / "stdout.log"),
        stderr_path=str(workspace.root / "stderr.log"),
    )
    records = collector.collect(_manifest(), workspace, "run-1", outcome, metrics_file=None)
    assert len(records) == 2
    stdout = next(record for record in records if record.artifact_type.value == "STDOUT")
    expected = hashlib.sha256(b"hello\n").hexdigest()
    assert stdout.sha256 == expected
    assert stdout.size == 6
    assert Path(stdout.local_path).exists()


def test_sensitive_artifact_marked(tmp_path: Path) -> None:
    provider = WorkspaceProviderImpl(tmp_path / "root")
    workspace = provider.provision(_manifest(), "run-2")
    (workspace.root / ".env").write_text("TOKEN=x", encoding="utf-8")
    collector = ArtifactCollector(provider)
    outcome = RunOutcome(
        exit_code=0,
        completed=True,
        timed_out=False,
        interrupted=False,
        stdout_path=str(workspace.root / ".env"),
        stderr_path=None,
    )
    records = collector.collect(_manifest(), workspace, "run-2", outcome, metrics_file=None)
    assert len(records) == 1
    assert records[0].sensitive is True


def test_artifact_path_escape_rejected(tmp_path: Path) -> None:
    provider = WorkspaceProviderImpl(tmp_path / "root")
    workspace = provider.provision(_manifest(), "run-3")
    outside = tmp_path / "outside.txt"
    outside.write_text("secret", encoding="utf-8")
    collector = ArtifactCollector(provider)
    outcome = RunOutcome(
        exit_code=0,
        completed=True,
        timed_out=False,
        interrupted=False,
        stdout_path=str(outside),
        stderr_path=None,
    )
    records = collector.collect(_manifest(), workspace, "run-3", outcome, metrics_file=None)
    assert records == []


def test_oversized_artifact_skipped(tmp_path: Path) -> None:
    provider = WorkspaceProviderImpl(tmp_path / "root")
    workspace = provider.provision(_manifest(), "run-4")
    (workspace.root / "big.log").write_bytes(b"x" * 2048)
    collector = ArtifactCollector(provider, max_bytes=1024)
    outcome = RunOutcome(
        exit_code=0,
        completed=True,
        timed_out=False,
        interrupted=False,
        stdout_path=str(workspace.root / "big.log"),
        stderr_path=None,
    )
    records = collector.collect(_manifest(), workspace, "run-4", outcome, metrics_file=None)
    assert records == []


def test_workspace_release_removes_tree(tmp_path: Path) -> None:
    provider = WorkspaceProviderImpl(tmp_path / "root")
    workspace = provider.provision(_manifest(), "run-5")
    assert workspace.root.exists()
    provider.release(workspace)
    assert not workspace.root.exists()


def test_workspace_path_escape_rejected(tmp_path: Path) -> None:
    provider = WorkspaceProviderImpl(tmp_path / "root")
    workspace = provider.provision(_manifest(), "run-6")
    with pytest.raises(RunnerSecurityError):
        provider.resolve_inside(workspace, "../escape.txt")
