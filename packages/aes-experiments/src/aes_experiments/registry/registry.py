"""Experiment Registry lifecycle: review, register, reject, supersede, archive."""

from __future__ import annotations

import uuid
from dataclasses import replace
from datetime import datetime, timedelta
from typing import Any

from aes_book.storage.compiler_repository import CompilerRepository
from aes_book.storage.repository import SourceRepository
from aes_core.errors import ErrorCode, OperationNotAllowedError, ReviewRequiredError
from aes_experiments.errors import ApprovalRequiredError, ExperimentError, ExperimentNotFoundError
from aes_experiments.evidence import ExperimentEvidence, node_id_for
from aes_experiments.model import (
    ApprovalDecision,
    ApprovalOperation,
    ApprovalRecord,
    ExperimentCandidate,
    ExperimentManifest,
    ExperimentType,
    GateDefinition,
    GateType,
    PreparationStatus,
    RegisteredExperiment,
    RegistryStatus,
    ResultStatus,
    RiskLevel,
    RunnerRegistration,
    UpstreamImportKind,
)
from aes_experiments.policy import policy_for, risk_for_manifest
from aes_experiments.storage.repository import ExperimentRepository

_AUTO_REVIEW_RULE = "experiment-auto-review-v1"


def _now() -> datetime:
    return datetime.now().astimezone().replace(tzinfo=None)


class ExperimentRegistryService:
    def __init__(
        self,
        experiment_repository: ExperimentRepository,
        compiler_repository: CompilerRepository,
        source_repository: SourceRepository,
        evidence: ExperimentEvidence,
    ) -> None:
        self.experiment_repository = experiment_repository
        self.compiler_repository = compiler_repository
        self.source_repository = source_repository
        self.evidence = evidence

    # ------------------------------------------------------------ review
    def review_queue(self) -> list[dict[str, Any]]:
        candidates = self.experiment_repository.list_candidates(
            status=RegistryStatus.REVIEW_REQUIRED.value
        )
        if not candidates:
            candidates = self.experiment_repository.list_candidates(
                status=RegistryStatus.CANDIDATE.value
            )
        return [candidate.to_dict() for candidate in candidates]

    def register(
        self,
        candidate_id: str,
        *,
        reviewer_id: str = "cli",
        reason: str,
        experiment_type: ExperimentType = ExperimentType.READING_ONLY,
        run_steps: list[list[str]] | None = None,
        setup_steps: list[list[str]] | None = None,
        cleanup_steps: list[list[str]] | None = None,
        execution_protocol: str | None = None,
        timeout: float | None = None,
        gates: list[GateDefinition] | None = None,
        fixtures: list[str] | None = None,
    ) -> RegisteredExperiment:
        candidate = self.experiment_repository.get_candidate(candidate_id)
        if candidate is None:
            raise ExperimentError(ErrorCode.OP_NOT_ALLOWED, f"unknown candidate {candidate_id}")
        existing = self.experiment_repository.get_experiment(candidate.experiment_id)
        if existing is not None:
            raise OperationNotAllowedError(
                ErrorCode.OP_NOT_ALLOWED,
                f"experiment {candidate.experiment_id} already registered",
            )

        compile_run = self.compiler_repository.get_run(candidate.compile_run_id)
        if compile_run is None:
            raise ExperimentError(
                ErrorCode.COMPILE_NOT_FOUND, f"unknown compile run {candidate.compile_run_id}"
            )
        snapshot = self.source_repository.get_snapshot(candidate.source_snapshot_id)
        if snapshot is None:
            raise ExperimentError(
                ErrorCode.SNAPSHOT_NOT_FOUND, f"unknown snapshot {candidate.source_snapshot_id}"
            )

        manifest = self.build_manifest(
            candidate,
            experiment_type=experiment_type,
            run_steps=run_steps or [],
            setup_steps=setup_steps or [],
            cleanup_steps=cleanup_steps or [],
            execution_protocol=execution_protocol,
            timeout=timeout,
            gates=gates,
            fixtures=fixtures,
        )
        if manifest.risk_level is RiskLevel.HIGH or manifest.risk_level is RiskLevel.CRITICAL:
            approval_ops = policy_for(manifest.experiment_type).required_approvals
            if ApprovalOperation.RUN_HIGH_RISK in approval_ops:
                raise ApprovalRequiredError(
                    f"experiment {manifest.experiment_id} is {manifest.risk_level.value} risk; "
                    "explicit approval is required before running",
                    details={"experiment_id": manifest.experiment_id},
                )

        now = _now()
        experiment = RegisteredExperiment(
            experiment_id=manifest.experiment_id,
            current_version=manifest.version,
            title=manifest.title,
            chapter=manifest.chapter,
            source_snapshot_id=manifest.source_snapshot_id,
            source_path=manifest.source_path,
            experiment_type=manifest.experiment_type,
            registry_status=RegistryStatus.REGISTERED,
            preparation_status=PreparationStatus.NOT_PREPARED,
            risk_level=manifest.risk_level,
            upstream_declared_status=manifest.upstream_declared_status,
            upstream_status_raw=manifest.upstream_status_raw,
            latest_result=None,
            content_hash=manifest.content_hash,
            created_at=now,
            updated_at=now,
        )
        self.experiment_repository.create_experiment(experiment)
        self.experiment_repository.create_version(
            manifest.experiment_id, manifest.version, manifest
        )
        for block_id in candidate.declaration_block_ids:
            self.experiment_repository.add_source(
                manifest.experiment_id,
                candidate.compile_run_id,
                candidate.source_snapshot_id,
                block_id,
                declaration_id=candidate.experiment_number,
            )
        for dependency in manifest.dependencies:
            self.experiment_repository.add_dependency(
                manifest.experiment_id,
                manifest.version,
                dependency,
            )
        for repository_ref in manifest.external_repositories:
            self.experiment_repository.add_external_repository(
                manifest.experiment_id,
                manifest.version,
                str(repository_ref.get("repository_url") or repository_ref.get("url", "")),
                commit_sha=repository_ref.get("commit_sha") or repository_ref.get("commit"),
                license_id=repository_ref.get("license_id"),
                license_review_required=bool(
                    repository_ref.get("license_review_required", True)
                ),
                status="REGISTERED",
                risk=manifest.risk_level.value,
            )
        for gate in manifest.acceptance_gates:
            self.evidence.register_gate(
                experiment_id=manifest.experiment_id,
                manifest_version=manifest.version,
                gate_id=gate.gate_id,
                description=gate.description,
            )
        self.evidence.register_experiment(
            experiment_id=manifest.experiment_id,
            version=manifest.version,
            source_snapshot_id=manifest.source_snapshot_id,
            source_id=compile_run.source_id,
            title=manifest.title,
            chapter=manifest.chapter,
            declaration_block_ids=candidate.declaration_block_ids,
            compile_run_id=candidate.compile_run_id,
        )
        self.experiment_repository.record_review(
            decision="REGISTER",
            reviewer_id=reviewer_id,
            reason=reason,
            experiment_id=manifest.experiment_id,
            candidate_id=candidate_id,
            reviewer_type="HUMAN",
        )
        self.experiment_repository.update_candidate_status(
            candidate_id, RegistryStatus.REGISTERED
        )
        return self.experiment_repository.get_experiment(manifest.experiment_id)  # type: ignore[return-value]

    def build_manifest(
        self,
        candidate: ExperimentCandidate,
        *,
        experiment_type: ExperimentType = ExperimentType.READING_ONLY,
        run_steps: list[list[str]] | None = None,
        setup_steps: list[list[str]] | None = None,
        cleanup_steps: list[list[str]] | None = None,
        execution_protocol: str | None = None,
        timeout: float | None = None,
        gates: list[GateDefinition] | None = None,
        fixtures: list[str] | None = None,
    ) -> ExperimentManifest:
        policy = policy_for(experiment_type)
        gate_definitions = gates or []
        if not gate_definitions:
            for index, gate_text in enumerate(candidate.gates or ["验收门禁通过"], start=1):
                gate_definitions.append(
                    GateDefinition(
                        gate_id=f"gate-{index}",
                        description=gate_text[:200],
                        gate_type=GateType.MANUAL_REVIEW,
                        blocking=True,
                    )
                )
        external_repositories: list[dict[str, Any]] = []
        licenses: list[dict[str, Any]] = []
        if candidate.external_repository:
            license_review_required = True
            license_id = None
            for ref in self.source_repository.external_references(
                candidate.source_snapshot_id
            ):
                if ref.repository_url == candidate.external_repository:
                    license_id = ref.license_id
                    license_review_required = ref.license_review_required
                    break
            external_repositories.append(
                {
                    "repository_url": candidate.external_repository,
                    "commit_sha": candidate.external_commit,
                    "license_id": license_id,
                    "license_review_required": license_review_required,
                    "local_clone_allowed": not license_review_required,
                }
            )
            licenses.append(
                {
                    "repository_url": candidate.external_repository,
                    "license_id": license_id,
                    "license_review_required": license_review_required,
                }
            )
        risk = risk_for_manifest(
            experiment_type, has_external_repo=bool(candidate.external_repository)
        )
        manifest = ExperimentManifest(
            experiment_id=candidate.experiment_id,
            version=1,
            title=candidate.title,
            description=candidate.purpose,
            chapter=candidate.chapter,
            source_snapshot_id=candidate.source_snapshot_id,
            source_path=candidate.source_file,
            source_blocks=candidate.declaration_block_ids,
            declaration_ids=candidate.declaration_block_ids,
            experiment_type=experiment_type,
            purpose=candidate.purpose,
            hypotheses=[],
            scope="",
            inputs=[],
            datasets=[],
            fixtures=fixtures or [],
            environment={},
            runtime="",
            dependencies=[],
            external_services=[],
            models=[],
            hardware={},
            credentials=[],
            network_policy=policy.network_policy,
            filesystem_policy={"workspace_only": True},
            execution_protocol=execution_protocol or candidate.purpose or "registration only",
            setup_steps=setup_steps or [],
            run_steps=run_steps or [],
            cleanup_steps=cleanup_steps or [],
            metrics=candidate.metrics,
            acceptance_gates=gate_definitions,
            timeout=timeout or policy.default_timeout,
            resource_limits=dict(policy.default_resource_limits),
            expected_artifacts=[],
            external_repositories=external_repositories,
            licenses=licenses,
            risk_level=risk,
            approval_policy=[op.value for op in policy.required_approvals],
            upstream_declared_status=(
                candidate.upstream.upstream_declared_status if candidate.upstream else None
            ),
            upstream_status_raw=candidate.upstream.upstream_status_raw if candidate.upstream else None,
            upstream_status_source=(
                candidate.upstream.upstream_status_source if candidate.upstream else None
            ),
            aes_status="REGISTERED",
            registry_status=RegistryStatus.REGISTERED,
            preparation_status=PreparationStatus.NOT_PREPARED,
            latest_result=None,
            maintainer="aes",
            created_at=_now(),
            updated_at=_now(),
        )
        content_hash = manifest.hash_payload()
        return replace(manifest, content_hash=content_hash)

    def reject(
        self,
        candidate_id: str,
        *,
        reviewer_id: str = "cli",
        reason: str,
    ) -> ExperimentCandidate:
        candidate = self.experiment_repository.get_candidate(candidate_id)
        if candidate is None:
            raise ExperimentError(ErrorCode.OP_NOT_ALLOWED, f"unknown candidate {candidate_id}")
        self.experiment_repository.update_candidate_status(candidate_id, RegistryStatus.REJECTED)
        self.experiment_repository.record_review(
            decision="REJECT",
            reviewer_id=reviewer_id,
            reason=reason,
            candidate_id=candidate_id,
        )
        return self.experiment_repository.get_candidate(candidate_id)  # type: ignore[return-value]

    def supersede(
        self,
        experiment_id: str,
        *,
        reviewer_id: str = "cli",
        reason: str,
    ) -> RegisteredExperiment:
        experiment = self.experiment_repository.get_experiment(experiment_id)
        if experiment is None:
            raise ExperimentNotFoundError(experiment_id)
        self.experiment_repository.update_experiment(
            experiment_id, registry_status=RegistryStatus.SUPERSEDED
        )
        self.experiment_repository.record_review(
            decision="SUPERSEDE",
            reviewer_id=reviewer_id,
            reason=reason,
            experiment_id=experiment_id,
        )
        return self.experiment_repository.get_experiment(experiment_id)  # type: ignore[return-value]

    def archive(
        self,
        experiment_id: str,
        *,
        reviewer_id: str = "cli",
        reason: str,
    ) -> RegisteredExperiment:
        experiment = self.experiment_repository.get_experiment(experiment_id)
        if experiment is None:
            raise ExperimentNotFoundError(experiment_id)
        self.experiment_repository.update_experiment(
            experiment_id, registry_status=RegistryStatus.ARCHIVED
        )
        self.experiment_repository.record_review(
            decision="ARCHIVE",
            reviewer_id=reviewer_id,
            reason=reason,
            experiment_id=experiment_id,
        )
        return self.experiment_repository.get_experiment(experiment_id)  # type: ignore[return-value]

    def review_result(
        self,
        result_id: str,
        *,
        reviewer_id: str = "cli",
        reason: str,
        decision: str = "ACCEPT",
    ) -> None:
        result = self.experiment_repository.get_result(result_id)
        if result is None:
            raise ExperimentError(ErrorCode.OP_NOT_ALLOWED, f"unknown result {result_id}")
        self.experiment_repository.update_result_review_status(result_id, decision)
        self.experiment_repository.record_review(
            decision=f"RESULT_{decision}",
            reviewer_id=reviewer_id,
            reason=reason,
            experiment_id=result.experiment_id,
        )
        decision_id = f"dec:{uuid.uuid4().hex}"
        self.evidence.record_review_decision(
            decision_id=decision_id,
            target_node_id=node_id_for("ExperimentResult", result_id),
            decision=f"RESULT_{decision}",
            reason=reason,
        )

    # ----------------------------------------------------------- approvals
    def request_approval(
        self,
        experiment_id: str,
        operation: ApprovalOperation,
        *,
        scope: str = "",
        reason: str = "",
        expires_in_hours: float = 24.0,
        approver: str = "human",
    ) -> ApprovalRecord:
        experiment = self.experiment_repository.get_experiment(experiment_id)
        if experiment is None:
            raise ExperimentNotFoundError(experiment_id)
        version = self.experiment_repository.latest_version(experiment_id) or 1
        approval = ApprovalRecord(
            approval_id=uuid.uuid4().hex,
            experiment_id=experiment_id,
            manifest_version=version,
            operation=operation,
            scope=scope,
            requested_at=_now(),
            decision=ApprovalDecision.PENDING,
            reason=reason,
            expires_at=_now() + timedelta(hours=expires_in_hours),
            approver=approver,
        )
        self.experiment_repository.create_approval(approval)
        return approval

    def approve(
        self,
        approval_id: str,
        *,
        reviewer_id: str = "cli",
        reason: str,
        expires_at: datetime | None = None,
    ) -> ApprovalRecord:
        approval = self.experiment_repository.get_approval(approval_id)
        if approval is None:
            raise ExperimentError(ErrorCode.OP_NOT_ALLOWED, f"unknown approval {approval_id}")
        now = _now()
        self.experiment_repository.update_approval(
            approval_id,
            decision=ApprovalDecision.APPROVED,
            reason=reason,
            approved_at=now,
        )
        self.experiment_repository.record_review(
            decision=f"APPROVE_{approval.operation.value}",
            reviewer_id=reviewer_id,
            reason=reason,
            experiment_id=approval.experiment_id,
        )
        return self.experiment_repository.get_approval(approval_id)  # type: ignore[return-value]

    def deny(self, approval_id: str, *, reviewer_id: str = "cli", reason: str) -> ApprovalRecord:
        approval = self.experiment_repository.get_approval(approval_id)
        if approval is None:
            raise ExperimentError(ErrorCode.OP_NOT_ALLOWED, f"unknown approval {approval_id}")
        self.experiment_repository.update_approval(
            approval_id,
            decision=ApprovalDecision.DENIED,
            reason=reason,
            approved_at=_now(),
        )
        return self.experiment_repository.get_approval(approval_id)  # type: ignore[return-value]

    def required_approvals(self, experiment_id: str) -> list[str]:
        experiment = self.experiment_repository.get_experiment(experiment_id)
        if experiment is None:
            raise ExperimentNotFoundError(experiment_id)
        manifest = self._latest_manifest(experiment_id)
        if manifest is None:
            return []
        return list(manifest.approval_policy)

    def _latest_manifest(self, experiment_id: str) -> ExperimentManifest | None:
        version = self.experiment_repository.latest_version(experiment_id)
        if not version:
            return None
        fetched = self.experiment_repository.get_version(experiment_id, version)
        return fetched[1] if fetched else None

    # ----------------------------------------------------------- preparation
    def prepare(
        self,
        experiment_id: str,
        *,
        dependency_ok: bool = True,
        credential_ok: bool = True,
        hardware_ok: bool = True,
        reviewer_id: str = "cli",
    ) -> RegisteredExperiment:
        experiment = self.experiment_repository.get_experiment(experiment_id)
        if experiment is None:
            raise ExperimentNotFoundError(experiment_id)
        manifest = self._latest_manifest(experiment_id)
        if manifest is None:
            raise ExperimentError(
                ErrorCode.OP_NOT_ALLOWED, f"experiment {experiment_id} has no manifest version"
            )

        if manifest.credentials:
            if not credential_ok:
                self.experiment_repository.update_experiment(
                    experiment_id, preparation_status=PreparationStatus.CREDENTIAL_BLOCKED
                )
                return self.experiment_repository.get_experiment(experiment_id)  # type: ignore[return-value]
        if manifest.external_repositories:
            any_review = any(
                repo.get("license_review_required", True)
                for repo in manifest.external_repositories
            )
            if any_review:
                self.experiment_repository.update_experiment(
                    experiment_id, preparation_status=PreparationStatus.LICENSE_BLOCKED
                )
                return self.experiment_repository.get_experiment(experiment_id)  # type: ignore[return-value]
        if manifest.hardware and not hardware_ok:
            self.experiment_repository.update_experiment(
                experiment_id, preparation_status=PreparationStatus.HARDWARE_BLOCKED
            )
            return self.experiment_repository.get_experiment(experiment_id)  # type: ignore[return-value]
        if manifest.dependencies and not dependency_ok:
            self.experiment_repository.update_experiment(
                experiment_id, preparation_status=PreparationStatus.DEPENDENCY_BLOCKED
            )
            return self.experiment_repository.get_experiment(experiment_id)  # type: ignore[return-value]

        self.experiment_repository.update_experiment(
            experiment_id, preparation_status=PreparationStatus.READY
        )
        self.experiment_repository.record_review(
            decision="PREPARE_READY",
            reviewer_id=reviewer_id,
            reason="environment/dependency check passed",
            experiment_id=experiment_id,
        )
        return self.experiment_repository.get_experiment(experiment_id)  # type: ignore[return-value]

    def upsert_runner(self, registration: RunnerRegistration) -> None:
        self.experiment_repository.upsert_runner(registration)

    def list_runners(self) -> list[RunnerRegistration]:
        return self.experiment_repository.list_runners()
