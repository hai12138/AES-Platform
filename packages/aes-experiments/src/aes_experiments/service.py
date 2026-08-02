"""ExperimentService: orchestrates discovery, registry, harness and reporting."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from aes_book.storage.compiler_repository import CompilerRepository
from aes_book.storage.repository import SourceRepository
from aes_core.errors import ErrorCode, OperationNotAllowedError
from aes_experiments.errors import ExperimentError, ExperimentNotFoundError
from aes_experiments.evidence import ExperimentEvidence
from aes_experiments.harness.harness import ExperimentHarness, HarnessPlan, seed_fixtures_from_snapshot
from aes_experiments.model import (
    ApprovalDecision,
    ApprovalOperation,
    ExperimentManifest,
    ExperimentType,
    GateDefinition,
    PreparationStatus,
    RegistryStatus,
    ResultStatus,
    RunnerRegistration,
)
from aes_experiments.registry.discover import ExperimentDiscoverer
from aes_experiments.registry.registry import ExperimentRegistryService
from aes_experiments.storage.repository import ExperimentRepository


class ExperimentService:
    def __init__(
        self,
        *,
        repository: ExperimentRepository,
        compiler_repository: CompilerRepository,
        source_repository: SourceRepository,
        evidence: ExperimentEvidence,
        experiments_root: str | Path,
        sources_root: str | Path | None = None,
        allow_shell: bool = False,
    ) -> None:
        self.repository = repository
        self.compiler_repository = compiler_repository
        self.source_repository = source_repository
        self.evidence = evidence
        self.discoverer = ExperimentDiscoverer(
            compiler_repository, source_repository, repository, repository.handle
        )
        self.registry = ExperimentRegistryService(
            repository, compiler_repository, source_repository, evidence
        )
        fixture_seeder = None
        if sources_root is not None:

            def _commit_for_snapshot(snapshot_id: str) -> str | None:
                snapshot = source_repository.get_snapshot(snapshot_id)
                return snapshot.commit_sha if snapshot else None

            fixture_seeder = seed_fixtures_from_snapshot(
                sources_root,
                source_id_for_snapshot=repository.source_id_for_snapshot,
                commit_for_snapshot=_commit_for_snapshot,
            )
        self.harness = ExperimentHarness(
            repository,
            evidence,
            experiments_root=experiments_root,
            allow_shell=allow_shell,
            fixture_seeder=fixture_seeder,
        )

    # ------------------------------------------------------------ discovery
    def discover(self, compile_run_id: str, *, incremental: bool = True) -> dict[str, Any]:
        result = self.discoverer.discover(compile_run_id, incremental=incremental)
        return result.to_dict()

    def candidates(
        self, *, status: str | None = None, compile_run_id: str | None = None
    ) -> list[dict[str, Any]]:
        return [
            candidate.to_dict()
            for candidate in self.repository.list_candidates(
                status=status, compile_run_id=compile_run_id
            )
        ]

    def review_queue(self) -> list[dict[str, Any]]:
        return self.registry.review_queue()

    def register(
        self,
        candidate_id: str,
        *,
        reason: str,
        experiment_type: str | None = None,
        run_steps: list[list[str]] | None = None,
        setup_steps: list[list[str]] | None = None,
        cleanup_steps: list[list[str]] | None = None,
        execution_protocol: str | None = None,
        timeout: float | None = None,
        gates: list[GateDefinition] | None = None,
        fixtures: list[str] | None = None,
    ) -> dict[str, Any]:
        experiment = self.registry.register(
            candidate_id,
            reviewer_id="cli",
            reason=reason,
            experiment_type=ExperimentType(experiment_type or "READING_ONLY"),
            run_steps=run_steps,
            setup_steps=setup_steps,
            cleanup_steps=cleanup_steps,
            execution_protocol=execution_protocol,
            timeout=timeout,
            gates=gates,
            fixtures=fixtures,
        )
        return experiment.to_dict()

    def reject(self, candidate_id: str, *, reason: str) -> dict[str, Any]:
        candidate = self.registry.reject(candidate_id, reviewer_id="cli", reason=reason)
        return candidate.to_dict()

    def supersede(self, experiment_id: str, *, reason: str) -> dict[str, Any]:
        return self.registry.supersede(experiment_id, reviewer_id="cli", reason=reason).to_dict()

    def archive(self, experiment_id: str, *, reason: str) -> dict[str, Any]:
        return self.registry.archive(experiment_id, reviewer_id="cli", reason=reason).to_dict()

    def inspect(self, experiment_id: str) -> dict[str, Any]:
        experiment = self.repository.get_experiment(experiment_id)
        if experiment is None:
            raise ExperimentNotFoundError(experiment_id)
        data = experiment.to_dict()
        data["current_version"] = self.repository.latest_version(experiment_id)
        data["versions"] = self.repository.list_versions(experiment_id)
        data["sources"] = self.repository.sources_for_experiment(experiment_id)
        data["dependencies"] = self.repository.dependencies_for_experiment(experiment_id)
        data["external_repositories"] = self.repository.external_repositories_for_experiment(
            experiment_id
        )
        data["reviews"] = self.repository.reviews(experiment_id)
        data["approvals"] = [
            approval.to_dict()
            for approval in self.repository.approvals_for_experiment(experiment_id)
        ]
        data["runs"] = [
            run.to_dict() for run in self.repository.list_runs(experiment_id)
        ]
        data["results"] = [
            result.to_dict() for result in self.repository.list_results(experiment_id)
        ]
        return data

    def status(self, experiment_id: str) -> dict[str, Any]:
        experiment = self.repository.get_experiment(experiment_id)
        if experiment is None:
            raise ExperimentNotFoundError(experiment_id)
        return {
            "experiment_id": experiment.experiment_id,
            "registry_status": experiment.registry_status.value,
            "preparation_status": experiment.preparation_status.value,
            "latest_result": experiment.latest_result.value if experiment.latest_result else None,
            "current_version": self.repository.latest_version(experiment_id),
        }

    # ------------------------------------------------------------- approvals
    def list_approvals(
        self, experiment_id: str, *, pending_only: bool = False
    ) -> list[dict[str, Any]]:
        approvals = self.repository.approvals_for_experiment(experiment_id)
        if pending_only:
            approvals = [
                approval
                for approval in approvals
                if approval.decision is ApprovalDecision.PENDING
            ]
        return [approval.to_dict() for approval in approvals]

    def request_approval(
        self,
        experiment_id: str,
        operation: str,
        *,
        scope: str = "",
        reason: str = "",
        expires_in_hours: float = 24.0,
    ) -> dict[str, Any]:
        approval = self.registry.request_approval(
            experiment_id,
            ApprovalOperation(operation),
            scope=scope,
            reason=reason,
            expires_in_hours=expires_in_hours,
        )
        return approval.to_dict()

    def approve(self, approval_id: str, *, reason: str) -> dict[str, Any]:
        return self.registry.approve(approval_id, reviewer_id="cli", reason=reason).to_dict()

    def deny(self, approval_id: str, *, reason: str) -> dict[str, Any]:
        return self.registry.deny(approval_id, reviewer_id="cli", reason=reason).to_dict()

    # ------------------------------------------------------------ execution
    def prepare(
        self,
        experiment_id: str,
        *,
        dependency_ok: bool = True,
        credential_ok: bool = True,
        hardware_ok: bool = True,
    ) -> dict[str, Any]:
        return self.registry.prepare(
            experiment_id,
            dependency_ok=dependency_ok,
            credential_ok=credential_ok,
            hardware_ok=hardware_ok,
        ).to_dict()

    def plan(self, experiment_id: str, manifest_version: int | None = None) -> dict[str, Any]:
        return self.harness.plan(experiment_id, manifest_version).to_dict()

    def run(
        self,
        experiment_id: str,
        *,
        manifest_version: int | None = None,
        dry_run: bool = False,
        keep_workspace: bool = False,
    ) -> dict[str, Any]:
        result = self.harness.run(
            experiment_id,
            manifest_version=manifest_version,
            dry_run=dry_run,
            keep_workspace=keep_workspace,
        )
        if isinstance(result, HarnessPlan):
            return {"plan": result.to_dict(), "dry_run": True}
        return result.to_dict()

    def cancel(self, run_id: str, *, reason: str = "user cancelled") -> dict[str, Any]:
        return self.harness.cancel(run_id, reason=reason).to_dict()

    def runs(self, experiment_id: str) -> list[dict[str, Any]]:
        return [run.to_dict() for run in self.repository.list_runs(experiment_id)]

    def result(self, run_id: str) -> dict[str, Any]:
        result = self.repository.result_for_run(run_id)
        if result is None:
            raise ExperimentError(
                ErrorCode.OP_NOT_ALLOWED, f"no result for run {run_id}"
            )
        return result.to_dict()

    def artifacts(self, run_id: str) -> list[dict[str, Any]]:
        return self.repository.artifacts_for_run(run_id)

    def reproduce(self, run_id: str, *, dry_run: bool = False) -> dict[str, Any]:
        return self.harness.reproduce(run_id, dry_run=dry_run)

    def review_result(
        self, result_id: str, *, reason: str, decision: str = "ACCEPT"
    ) -> None:
        self.registry.review_result(result_id, reviewer_id="cli", reason=reason, decision=decision)

    # --------------------------------------------------------------- report
    def report(self, experiment_id: str | None = None) -> dict[str, Any]:
        experiments = (
            [self.repository.get_experiment(experiment_id)]
            if experiment_id
            else self.repository.list_experiments()
        )
        experiments = [experiment for experiment in experiments if experiment is not None]
        rows: list[dict[str, Any]] = []
        counts = {
            "source_exists": 0,
            "runnable": 0,
            "passed": 0,
            "failed": 0,
            "partial": 0,
            "review_required": 0,
            "skipped": 0,
        }
        for experiment in experiments:
            runs = self.repository.list_runs(experiment.experiment_id)
            results = self.repository.list_results(experiment.experiment_id)
            last_result = results[-1] if results else None
            source_exists = bool(
                self.repository.sources_for_experiment(experiment.experiment_id)
            )
            runnable = experiment.preparation_status is PreparationStatus.READY
            if source_exists:
                counts["source_exists"] += 1
            if runnable:
                counts["runnable"] += 1
            latest_status = (
                last_result.status.value if last_result else experiment.latest_result.value if experiment.latest_result else "NOT_RUN"
            )
            if latest_status == "PASSED":
                counts["passed"] += 1
            elif latest_status in ("FAILED", "INVALID"):
                counts["failed"] += 1
            elif latest_status == "PARTIAL":
                counts["partial"] += 1
            elif latest_status == "SKIPPED":
                counts["skipped"] += 1
            else:
                counts["review_required"] += 1
            rows.append(
                {
                    "experiment_id": experiment.experiment_id,
                    "chapter": experiment.chapter,
                    "title": experiment.title,
                    "registry_status": experiment.registry_status.value,
                    "preparation_status": experiment.preparation_status.value,
                    "latest_result": latest_status,
                    "last_run_id": runs[-1].run_id if runs else None,
                    "last_run_at": runs[-1].completed_at if runs else None,
                    "source_exists": source_exists,
                    "runnable": runnable,
                    "upstream_declared_status": experiment.upstream_declared_status,
                    "source_snapshot_id": experiment.source_snapshot_id,
                }
            )
        return {"experiment_count": len(rows), "counts": counts, "experiments": rows}

    # ------------------------------------------------------------ validate
    def validate(self) -> dict[str, Any]:
        issues: list[str] = []
        evidence_issues = self.evidence.validate()
        issues.extend(f"evidence: {issue}" for issue in evidence_issues)
        experiments = self.repository.list_experiments()
        for experiment in experiments:
            version = self.repository.latest_version(experiment.experiment_id)
            if version != experiment.current_version and experiment.current_version != 0:
                issues.append(
                    f"experiment {experiment.experiment_id}: version mismatch "
                    f"(row {experiment.current_version}, versions {version})"
                )
        return {"valid": not issues, "issues": issues, "experiment_count": len(experiments)}
