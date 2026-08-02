"""Experiment Harness orchestrator (S5)."""

from __future__ import annotations

import json
import os
import shutil
import uuid
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Callable

from aes_core.errors import ErrorCode, OperationNotAllowedError
from aes_core.paths import resolve_within_root
from aes_experiments.errors import ApprovalRequiredError, ExperimentError, ExperimentNotFoundError
from aes_experiments.evidence import ExperimentEvidence
from aes_experiments.harness.approval import ApprovalProvider, ScopedApprovalProvider
from aes_experiments.harness.artifacts import ArtifactCollector
from aes_experiments.harness.base import (
    CleanupHandler,
    ExperimentRunner,
    RunOutcome,
    Workspace,
)
from aes_experiments.harness.environment import LocalEnvironmentProvider
from aes_experiments.harness.gates import DeterministicGateEvaluator
from aes_experiments.harness.metrics import JsonMetricCollector
from aes_experiments.harness.process import ProcessRunner
from aes_experiments.harness.runners import (
    ProcessExperimentRunner,
    RegistrationOnlyRunner,
    ShellExperimentRunner,
    select_runner,
)
from aes_experiments.harness.workspace import WorkspaceProviderImpl
from aes_experiments.model import (
    ApprovalDecision,
    ApprovalOperation,
    ExperimentManifest,
    ExperimentRun,
    GateResult,
    PreparationStatus,
    RegistryStatus,
    ResultRecord,
    ResultStatus,
    RunStatus,
    RunnerRegistration,
)
from aes_experiments.policy import policy_for, reproducibility_label
from aes_experiments.storage.repository import ExperimentRepository


def _now() -> datetime:
    return datetime.now().astimezone().replace(tzinfo=None)


@dataclass(frozen=True)
class HarnessPlan:
    experiment_id: str
    manifest_version: int
    experiment_type: str
    execution_mode: str
    risk_level: str
    reproducibility: str
    network_policy: str
    required_approvals: list[str] = field(default_factory=list)
    pending_approvals: list[str] = field(default_factory=list)
    commands: list[list[str]] = field(default_factory=list)
    filesystem_policy: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "experiment_id": self.experiment_id,
            "manifest_version": self.manifest_version,
            "experiment_type": self.experiment_type,
            "execution_mode": self.execution_mode,
            "risk_level": self.risk_level,
            "reproducibility": self.reproducibility,
            "network_policy": self.network_policy,
            "required_approvals": self.required_approvals,
            "pending_approvals": self.pending_approvals,
            "commands": self.commands,
            "filesystem_policy": self.filesystem_policy,
        }


class ExperimentHarness:
    def __init__(
        self,
        repository: ExperimentRepository,
        evidence: ExperimentEvidence,
        *,
        experiments_root: str | Path,
        allow_shell: bool = False,
        fixture_seeder: Callable[[ExperimentManifest, Workspace], None] | None = None,
    ) -> None:
        self.repository = repository
        self.evidence = evidence
        self.workspace_provider = WorkspaceProviderImpl(experiments_root)
        self.process_runner = ProcessRunner(allow_shell=allow_shell)
        self.runners: dict[str, ExperimentRunner] = {
            RegistrationOnlyRunner.runner_id: RegistrationOnlyRunner(),
            ProcessExperimentRunner.runner_id: ProcessExperimentRunner(self.process_runner),
            ShellExperimentRunner.runner_id: ShellExperimentRunner(allow_shell=allow_shell),
        }
        self.environment_provider = LocalEnvironmentProvider(self.workspace_provider)
        self.gate_evaluator = DeterministicGateEvaluator()
        self.metric_collector = JsonMetricCollector()
        self.artifact_collector = ArtifactCollector(
            self.workspace_provider,
            artifacts_root=Path(experiments_root) / "artifacts",
        )
        self.approval_provider: ApprovalProvider = ScopedApprovalProvider(allow_shell=allow_shell)
        self.cleanup_handler: CleanupHandler = _WorkspaceCleanup(self.workspace_provider)
        self.fixture_seeder = fixture_seeder

    def plan(self, experiment_id: str, manifest_version: int | None = None) -> HarnessPlan:
        experiment = self.repository.get_experiment(experiment_id)
        if experiment is None:
            raise ExperimentNotFoundError(experiment_id)
        manifest = self._manifest(experiment_id, manifest_version)
        policy = policy_for(manifest.experiment_type)
        approvals = self.repository.approvals_for_experiment(experiment_id)
        pending = [
            approval.operation.value
            for approval in approvals
            if approval.decision is ApprovalDecision.PENDING
        ]
        return HarnessPlan(
            experiment_id=experiment_id,
            manifest_version=manifest.version,
            experiment_type=manifest.experiment_type.value,
            execution_mode=policy.default_execution_mode.value,
            risk_level=manifest.risk_level.value,
            reproducibility=reproducibility_label(policy.reproducibility_level),
            network_policy=manifest.network_policy.value,
            required_approvals=list(manifest.approval_policy),
            pending_approvals=pending,
            commands=[list(step) for step in manifest.run_steps],
            filesystem_policy=dict(manifest.filesystem_policy),
        )

    def run(
        self,
        experiment_id: str,
        *,
        manifest_version: int | None = None,
        dry_run: bool = False,
        keep_workspace: bool = False,
    ) -> ExperimentRun | HarnessPlan:
        experiment = self.repository.get_experiment(experiment_id)
        if experiment is None:
            raise ExperimentNotFoundError(experiment_id)
        if experiment.registry_status not in (RegistryStatus.REGISTERED,):
            raise OperationNotAllowedError(
                ErrorCode.OP_NOT_ALLOWED,
                f"experiment {experiment_id} is not registered "
                f"(status {experiment.registry_status.value})",
            )
        manifest = self._manifest(experiment_id, manifest_version)
        plan = self.plan(experiment_id, manifest.version)
        if dry_run:
            return plan
        if experiment.preparation_status is not PreparationStatus.READY:
            raise OperationNotAllowedError(
                ErrorCode.OP_NOT_ALLOWED,
                f"experiment {experiment_id} is not READY "
                f"(preparation {experiment.preparation_status.value})",
            )

        approvals = self.repository.approvals_for_experiment(experiment_id)
        for operation in manifest.approval_policy:
            self.approval_provider.ensure(manifest, approvals, operation, "")
        if manifest.filesystem_policy.get("write_outside") is True:
            self.approval_provider.ensure(
                manifest,
                approvals,
                ApprovalOperation.WRITE_OUTSIDE_WORKSPACE.value,
                "write outside workspace",
            )
        if manifest.network_policy.value != "OFF":
            self.approval_provider.ensure(
                manifest, approvals, ApprovalOperation.ENABLE_NETWORK.value, ""
            )

        run_id = f"RUN-{uuid.uuid4().hex[:20]}"
        workspace: Workspace | None = None
        try:
            workspace = self.workspace_provider.provision(manifest, run_id)
            if self.fixture_seeder is not None:
                self.fixture_seeder(manifest, workspace)
            fingerprint = self.environment_provider.prepare(manifest, workspace)
            env_id = self.repository.upsert_environment(fingerprint)
            self.evidence.register_environment(
                f"ENV-{fingerprint.fingerprint_hash[:12]}", fingerprint.fingerprint_hash
            )

            runner = select_runner(manifest, self.runners)
            run = ExperimentRun(
                run_id=run_id,
                experiment_id=experiment_id,
                manifest_version=manifest.version,
                source_snapshot_id=manifest.source_snapshot_id,
                source_commit=(
                    manifest.environment.get("git_commit") if manifest.environment else None
                ),
                runner_id=runner.runner_id,
                runner_version=runner.runner_version,
                harness_version="0.1.0",
                workspace_id=workspace.workspace_id,
                approval_ids=[approval.approval_id for approval in approvals],
                environment_fingerprint=fingerprint,
                status=RunStatus.PREPARING,
                started_at=_now(),
            )
            self.repository.create_run(run)
            self.repository.update_run_status(
                run_id,
                RunStatus.RUNNING,
                started_at=_now(),
            )
            self.evidence.register_run(
                experiment_id=experiment_id,
                run_id=run_id,
                manifest_version=manifest.version,
                source_snapshot_id=manifest.source_snapshot_id,
                source_id=self._source_id(experiment_id),
                environment_id=f"ENV-{fingerprint.fingerprint_hash[:12]}",
            )

            outcome = runner.run(manifest, workspace)
            terminal_status = self._terminal_run_status(outcome)
            self.repository.update_run_status(
                run_id,
                terminal_status,
                completed_at=_now(),
                exit_code=outcome.exit_code,
                termination_reason=self._termination_reason(outcome),
                resource_usage=outcome.resource_usage,
                error=outcome.error,
                stdout_artifact=outcome.stdout_path,
                stderr_artifact=outcome.stderr_path,
            )
            metrics = self.metric_collector.collect(manifest, workspace, outcome)
            gate_results = self.gate_evaluator.evaluate(manifest, metrics, outcome)
            missing = self.metric_collector.missing_required_metrics(manifest, metrics)
            if runner.runner_id == RegistrationOnlyRunner.runner_id:
                result_status = ResultStatus.SKIPPED
            else:
                result_status = self._classify(manifest, outcome, gate_results, missing)
            artifacts = self.artifact_collector.collect(
                manifest,
                workspace,
                run_id,
                outcome,
                metrics_file=str(Path(workspace.root) / "metrics.json"),
            )
            result = ResultRecord(
                result_id=f"RES-{uuid.uuid4().hex[:16]}",
                experiment_id=experiment_id,
                run_id=run_id,
                status=result_status,
                gate_results=gate_results,
                metrics=metrics,
                artifacts=artifacts,
                environment=fingerprint,
                started_at=run.started_at or _now(),
                finished_at=_now(),
                runner_version=runner.runner_version,
                exit_code=outcome.exit_code,
                summary=self._summary(result_status, gate_results, missing),
            )
            self.repository.persist_result(result, metrics=metrics, gate_results=gate_results, artifacts=artifacts)
            self.evidence.register_result(
                result_id=result.result_id,
                run_id=run_id,
                experiment_id=experiment_id,
                status=result_status.value,
                gate_results=[
                    {
                        **gate.to_dict(),
                        "manifest_version": manifest.version,
                        "description": next(
                            (
                                g.description
                                for g in manifest.acceptance_gates
                                if g.gate_id == gate.gate_id
                            ),
                            "",
                        ),
                    }
                    for gate in gate_results
                ],
                artifacts=[artifact.to_dict() for artifact in artifacts],
                environment_id=f"ENV-{fingerprint.fingerprint_hash[:12]}",
                source_id=self._source_id(experiment_id),
                snapshot_id=manifest.source_snapshot_id,
            )
            self.repository.update_experiment(experiment_id, latest_result=result_status)
            return self.repository.get_run(run_id)  # type: ignore[return-value]
        except Exception:
            try:
                self.repository.update_run_status(
                    run_id, RunStatus.INTERRUPTED, completed_at=_now()
                )
            except OperationNotAllowedError:
                pass  # run already reached a terminal state; keep original error
            raise
        finally:
            if workspace is not None and not keep_workspace:
                self.cleanup_handler.cleanup(workspace)

    def cancel(self, run_id: str, *, reason: str = "user cancelled") -> ExperimentRun:
        run = self.repository.get_run(run_id)
        if run is None:
            raise ExperimentError(ErrorCode.OP_NOT_ALLOWED, f"unknown run {run_id}")
        self.repository.update_run_status(
            run_id, RunStatus.CANCELLED, completed_at=_now(), error=reason
        )
        return self.repository.get_run(run_id)  # type: ignore[return-value]

    def reproduce(
        self,
        run_id: str,
        *,
        dry_run: bool = False,
    ) -> dict[str, Any]:
        original = self.repository.get_run(run_id)
        if original is None:
            raise ExperimentError(ErrorCode.OP_NOT_ALLOWED, f"unknown run {run_id}")
        result = self.repository.result_for_run(run_id)
        plan = self.plan(original.experiment_id, original.manifest_version)
        if dry_run:
            return {"plan": plan.to_dict(), "original_run": run_id}
        new_run = self.run(
            original.experiment_id,
            manifest_version=original.manifest_version,
            keep_workspace=False,
        )
        assert isinstance(new_run, ExperimentRun)
        new_result = self.repository.result_for_run(new_run.run_id)
        same_environment = (
            original.environment_fingerprint is not None
            and new_run.environment_fingerprint is not None
            and original.environment_fingerprint.fingerprint_hash
            == new_run.environment_fingerprint.fingerprint_hash
        )
        reproducible = (
            result is not None
            and new_result is not None
            and result.status is new_result.status
            and same_environment
        )
        if new_result is not None and not reproducible:
            self.repository.update_result_review_status(new_result.result_id, "NOT_REPRODUCIBLE")
        return {
            "original_run": run_id,
            "original_result": result.status.value if result else None,
            "reproduced_run": new_run.run_id,
            "reproduced_result": new_result.status.value if new_result else None,
            "environment_match": same_environment,
            "reproducible": reproducible,
        }

    def _manifest(
        self, experiment_id: str, manifest_version: int | None
    ) -> ExperimentManifest:
        version = manifest_version or self.repository.latest_version(experiment_id)
        if not version:
            raise ExperimentError(
                ErrorCode.OP_NOT_ALLOWED, f"experiment {experiment_id} has no manifest"
            )
        fetched = self.repository.get_version(experiment_id, version)
        if fetched is None:
            raise ExperimentError(
                ErrorCode.OP_NOT_ALLOWED,
                f"experiment {experiment_id} has no manifest version {version}",
            )
        return fetched[1]

    def _source_id(self, experiment_id: str) -> str:
        sources = self.repository.sources_for_experiment(experiment_id)
        if not sources:
            return "unknown"
        source_id = self.repository.source_id_for_snapshot(sources[0]["source_snapshot_id"])
        return source_id or "unknown"

    @staticmethod
    def _terminal_run_status(outcome: RunOutcome) -> RunStatus:
        if outcome.timed_out:
            return RunStatus.TIMED_OUT
        if outcome.interrupted:
            return RunStatus.INTERRUPTED
        return RunStatus.COMPLETED

    @staticmethod
    def _termination_reason(outcome: RunOutcome) -> str | None:
        if outcome.timed_out:
            return "TIMED_OUT"
        if outcome.interrupted:
            return "INTERRUPTED"
        if outcome.exit_code != 0:
            return f"EXIT_{outcome.exit_code}"
        return None

    @staticmethod
    def _classify(
        manifest: ExperimentManifest,
        outcome: RunOutcome,
        gate_results: list[GateResult],
        missing_metrics: list[str],
    ) -> ResultStatus:
        if outcome.timed_out:
            return ResultStatus.FAILED
        if outcome.interrupted:
            return ResultStatus.INCONCLUSIVE
        if outcome.exit_code not in (None, 0):
            return ResultStatus.FAILED
        if not gate_results:
            return ResultStatus.INCONCLUSIVE if missing_metrics else ResultStatus.FAILED
        blocking_failed = [g for g in gate_results if g.blocking and not g.passed]
        nonblocking_failed = [g for g in gate_results if not g.blocking and not g.passed]
        manual_pending = any(
            "manual review" in g.reason for g in gate_results if not g.passed
        )
        if manual_pending:
            return ResultStatus.INCONCLUSIVE
        value_blocking_failed = [
            gate for gate in blocking_failed if "missing or invalid" not in gate.reason
        ]
        if value_blocking_failed:
            return ResultStatus.FAILED
        if missing_metrics:
            return ResultStatus.INCONCLUSIVE
        if nonblocking_failed:
            return ResultStatus.PARTIAL
        if all(g.passed for g in gate_results):
            return ResultStatus.PASSED
        return ResultStatus.INCONCLUSIVE

    @staticmethod
    def _summary(
        status: ResultStatus, gate_results: list[GateResult], missing: list[str]
    ) -> str:
        passed = sum(1 for gate in gate_results if gate.passed)
        total = len(gate_results)
        parts = [f"status={status.value}", f"gates={passed}/{total}"]
        if missing:
            parts.append(f"missing_metrics={','.join(missing)}")
        return "; ".join(parts)

    @staticmethod
    def _replace_run(run: ExperimentRun, **changes: Any) -> ExperimentRun:
        from dataclasses import replace

        return replace(run, **changes)


def seed_fixtures_from_snapshot(
    sources_root: str | Path,
    *,
    source_id_for_snapshot: Callable[[str], str | None],
    commit_for_snapshot: Callable[[str], str | None],
) -> Callable[[ExperimentManifest, Workspace], None]:
    """Build a fixture seeder that copies manifest.fixtures from the snapshot tree."""

    from aes_book.mirror import layout

    def seed(manifest: ExperimentManifest, workspace: Workspace) -> None:
        if not manifest.fixtures:
            return
        source_id = source_id_for_snapshot(manifest.source_snapshot_id)
        commit = commit_for_snapshot(manifest.source_snapshot_id)
        if not source_id or not commit:
            raise ExperimentError(
                ErrorCode.SNAPSHOT_NOT_FOUND,
                f"cannot seed fixtures: unknown snapshot {manifest.source_snapshot_id}",
            )
        source_dir = layout.source_root(Path(sources_root).expanduser().resolve(), source_id)
        files_dir = layout.snapshot_dir(source_dir, commit) / "files"
        for fixture_rel in manifest.fixtures:
            source_path = resolve_within_root(files_dir, fixture_rel, must_exist=True)
            target_path = resolve_within_root(workspace.root, fixture_rel)
            target_path.parent.mkdir(parents=True, exist_ok=True)
            temp = target_path.with_suffix(target_path.suffix + ".tmp")
            try:
                shutil.copyfile(source_path, temp)
                os.replace(temp, target_path)
            except OSError as exc:
                temp.unlink(missing_ok=True)
                raise ExperimentError(
                    ErrorCode.FILE_WRITE_FAILED,
                    f"fixture seed failed for {fixture_rel}: {exc}",
                    cause=exc,
                ) from exc

    return seed


class _WorkspaceCleanup:
    """CleanupHandler adapter around WorkspaceProviderImpl.release."""

    def __init__(self, workspace_provider: WorkspaceProviderImpl) -> None:
        self.workspace_provider = workspace_provider

    def cleanup(self, workspace: Workspace) -> None:
        self.workspace_provider.release(workspace)
