"""Persistence for the S5 experiment domain."""

from __future__ import annotations

import json
import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import select, update

from aes_core.errors import ErrorCode, OperationNotAllowedError
from aes_book.storage.models import SourceSnapshotModel
from aes_experiments.model import (
    ApprovalDecision,
    ApprovalOperation,
    ApprovalRecord,
    ArtifactType,
    ArtifactRecord,
    EnvironmentFingerprint,
    ExperimentCandidate,
    ExperimentManifest,
    ExperimentRun,
    ExperimentType,
    ExperimentVersionRecord,
    GateResult,
    MetricResult,
    PreparationStatus,
    RegisteredExperiment,
    RegistryStatus,
    ResultRecord,
    ResultStatus,
    RiskLevel,
    RunStatus,
    RunnerRegistration,
    UpstreamImportKind,
    UpstreamStatusRecord,
)
from aes_experiments.storage.models import (
    ExperimentApprovalModel,
    ExperimentArtifactModel,
    ExperimentCandidateModel,
    ExperimentDependencyModel,
    ExperimentDiagnosticModel,
    ExperimentEnvironmentModel,
    ExperimentExternalRepositoryModel,
    ExperimentGateModel,
    ExperimentGateResultModel,
    ExperimentMetricModel,
    ExperimentModel,
    ExperimentResultModel,
    ExperimentReviewModel,
    ExperimentRunModel,
    ExperimentSourceModel,
    ExperimentVersionModel,
    RunnerRegistryModel,
)
from aes_storage.engine import StorageHandle

TERMINAL_RUN_STATUSES = {
    RunStatus.COMPLETED,
    RunStatus.FAILED,
    RunStatus.TIMED_OUT,
    RunStatus.CANCELLED,
    RunStatus.INTERRUPTED,
}


def _now() -> datetime:
    return datetime.now().astimezone().replace(tzinfo=None)


def _dumps(data: Any) -> str:
    return json.dumps(data, ensure_ascii=False, sort_keys=True, default=str)


def _loads(value: str | None, default: Any) -> Any:
    if not value:
        return default
    try:
        return json.loads(value)
    except json.JSONDecodeError:
        return default


class ExperimentRepository:
    def __init__(self, handle: StorageHandle) -> None:
        self.handle = handle

    # ------------------------------------------------------------ candidates
    def create_candidate(self, candidate: ExperimentCandidate) -> None:
        with self.handle.session() as session:
            session.add(
                ExperimentCandidateModel(
                    id=candidate.candidate_id,
                    experiment_id=candidate.experiment_id,
                    compile_run_id=candidate.compile_run_id,
                    source_snapshot_id=candidate.source_snapshot_id,
                    source_file=candidate.source_file,
                    title=candidate.title,
                    chapter=candidate.chapter,
                    experiment_number=candidate.experiment_number,
                    declaration_block_ids=_dumps(candidate.declaration_block_ids),
                    purpose=candidate.purpose,
                    steps=_dumps(candidate.steps),
                    metrics=_dumps(candidate.metrics),
                    gates=_dumps(candidate.gates),
                    environment_notes=_dumps(candidate.environment_notes),
                    external_repository=candidate.external_repository,
                    external_commit=candidate.external_commit,
                    missing_fields=_dumps(candidate.missing_fields),
                    registry_status=candidate.registry_status.value,
                    risk_level=candidate.risk_level.value,
                    upstream=_dumps(candidate.upstream.to_dict() if candidate.upstream else None),
                    dedup_key=candidate.dedup_key,
                    created_at=candidate.created_at or _now(),
                )
            )

    def get_candidate(self, candidate_id: str) -> ExperimentCandidate | None:
        with self.handle.session() as session:
            row = session.get(ExperimentCandidateModel, candidate_id)
            return _candidate_from_model(row) if row else None

    def list_candidates(
        self,
        *,
        status: str | None = None,
        compile_run_id: str | None = None,
    ) -> list[ExperimentCandidate]:
        with self.handle.session() as session:
            query = select(ExperimentCandidateModel).order_by(
                ExperimentCandidateModel.created_at
            )
            if status:
                query = query.where(ExperimentCandidateModel.registry_status == status)
            if compile_run_id:
                query = query.where(ExperimentCandidateModel.compile_run_id == compile_run_id)
            rows = session.scalars(query).all()
            return [_candidate_from_model(row) for row in rows]

    def candidates_by_dedup_key(self, dedup_key: str) -> list[ExperimentCandidate]:
        with self.handle.session() as session:
            rows = session.scalars(
                select(ExperimentCandidateModel).where(
                    ExperimentCandidateModel.dedup_key == dedup_key
                )
            ).all()
            return [_candidate_from_model(row) for row in rows]

    def update_candidate_status(self, candidate_id: str, status: RegistryStatus) -> None:
        with self.handle.session() as session:
            session.execute(
                update(ExperimentCandidateModel)
                .where(ExperimentCandidateModel.id == candidate_id)
                .values(registry_status=status.value)
            )

    # ----------------------------------------------------------- experiments
    def create_experiment(self, experiment: RegisteredExperiment) -> None:
        with self.handle.session() as session:
            session.add(
                ExperimentModel(
                    id=experiment.experiment_id,
                    title=experiment.title,
                    chapter=experiment.chapter,
                    source_snapshot_id=experiment.source_snapshot_id,
                    source_path=experiment.source_path,
                    experiment_type=experiment.experiment_type.value,
                    registry_status=experiment.registry_status.value,
                    preparation_status=experiment.preparation_status.value,
                    risk_level=experiment.risk_level.value,
                    upstream_declared_status=experiment.upstream_declared_status,
                    upstream_status_raw=experiment.upstream_status_raw,
                    latest_result=experiment.latest_result.value if experiment.latest_result else None,
                    content_hash=experiment.content_hash,
                    created_at=experiment.created_at,
                    updated_at=experiment.updated_at,
                )
            )

    def get_experiment(self, experiment_id: str) -> RegisteredExperiment | None:
        with self.handle.session() as session:
            row = session.get(ExperimentModel, experiment_id)
            return _experiment_from_model(row) if row else None

    def list_experiments(
        self,
        *,
        registry_status: str | None = None,
        experiment_type: str | None = None,
        risk_level: str | None = None,
        chapter: str | None = None,
    ) -> list[RegisteredExperiment]:
        with self.handle.session() as session:
            query = select(ExperimentModel).order_by(ExperimentModel.created_at)
            if registry_status:
                query = query.where(ExperimentModel.registry_status == registry_status)
            if experiment_type:
                query = query.where(ExperimentModel.experiment_type == experiment_type)
            if risk_level:
                query = query.where(ExperimentModel.risk_level == risk_level)
            if chapter:
                query = query.where(ExperimentModel.chapter == chapter)
            rows = session.scalars(query).all()
            return [_experiment_from_model(row) for row in rows]

    def update_experiment(
        self,
        experiment_id: str,
        *,
        registry_status: RegistryStatus | None = None,
        preparation_status: PreparationStatus | None = None,
        latest_result: ResultStatus | None = None,
        content_hash: str | None = None,
        risk_level: RiskLevel | None = None,
        upstream_declared_status: str | None = None,
        upstream_status_raw: str | None = None,
    ) -> None:
        values: dict[str, Any] = {"updated_at": _now()}
        if registry_status is not None:
            values["registry_status"] = registry_status.value
        if preparation_status is not None:
            values["preparation_status"] = preparation_status.value
        if latest_result is not None:
            values["latest_result"] = latest_result.value
        if content_hash is not None:
            values["content_hash"] = content_hash
        if risk_level is not None:
            values["risk_level"] = risk_level.value
        if upstream_declared_status is not None:
            values["upstream_declared_status"] = upstream_declared_status
        if upstream_status_raw is not None:
            values["upstream_status_raw"] = upstream_status_raw
        with self.handle.session() as session:
            session.execute(
                update(ExperimentModel).where(ExperimentModel.id == experiment_id).values(**values)
            )

    # -------------------------------------------------------------- versions
    def create_version(
        self,
        experiment_id: str,
        version: int,
        manifest: ExperimentManifest,
        supersedes_version: int | None = None,
    ) -> ExperimentVersionRecord:
        record = ExperimentVersionRecord(
            experiment_id=experiment_id,
            version=version,
            manifest_hash=manifest.content_hash or manifest.hash_payload(),
            supersedes_version=supersedes_version,
            created_at=_now(),
        )
        with self.handle.session() as session:
            session.add(
                ExperimentVersionModel(
                    id=uuid.uuid4().hex,
                    experiment_id=experiment_id,
                    version=version,
                    manifest=_dumps(manifest.to_dict()),
                    manifest_hash=record.manifest_hash,
                    supersedes_version=supersedes_version,
                    created_at=record.created_at,
                )
            )
        return record

    def get_version(
        self, experiment_id: str, version: int
    ) -> tuple[ExperimentVersionRecord, ExperimentManifest] | None:
        with self.handle.session() as session:
            row = session.scalar(
                select(ExperimentVersionModel).where(
                    ExperimentVersionModel.experiment_id == experiment_id,
                    ExperimentVersionModel.version == version,
                )
            )
            if row is None:
                return None
            record = ExperimentVersionRecord(
                experiment_id=row.experiment_id,
                version=row.version,
                manifest_hash=row.manifest_hash,
                supersedes_version=row.supersedes_version,
                created_at=row.created_at,
            )
            manifest = ExperimentManifest.from_dict(_loads(row.manifest, {}))
            return record, manifest

    def latest_version(self, experiment_id: str) -> int:
        with self.handle.session() as session:
            row = session.scalar(
                select(ExperimentVersionModel.version)
                .where(ExperimentVersionModel.experiment_id == experiment_id)
                .order_by(ExperimentVersionModel.version.desc())
            )
            return int(row) if row else 0

    def list_versions(self, experiment_id: str) -> list[dict[str, Any]]:
        with self.handle.session() as session:
            rows = session.scalars(
                select(ExperimentVersionModel)
                .where(ExperimentVersionModel.experiment_id == experiment_id)
                .order_by(ExperimentVersionModel.version)
            ).all()
            return [
                {
                    "version": row.version,
                    "manifest_hash": row.manifest_hash,
                    "supersedes_version": row.supersedes_version,
                    "created_at": row.created_at,
                }
                for row in rows
            ]

    # --------------------------------------------------------------- sources
    def add_source(
        self,
        experiment_id: str,
        compile_run_id: str,
        snapshot_id: str,
        block_id: str,
        *,
        declaration_id: str | None = None,
        role: str = "PRIMARY",
    ) -> None:
        with self.handle.session() as session:
            session.add(
                ExperimentSourceModel(
                    id=uuid.uuid4().hex,
                    experiment_id=experiment_id,
                    compile_run_id=compile_run_id,
                    source_snapshot_id=snapshot_id,
                    source_block_id=block_id,
                    declaration_id=declaration_id,
                    role=role,
                    created_at=_now(),
                )
            )

    def sources_for_experiment(self, experiment_id: str) -> list[dict[str, Any]]:
        with self.handle.session() as session:
            rows = session.scalars(
                select(ExperimentSourceModel).where(
                    ExperimentSourceModel.experiment_id == experiment_id
                )
            ).all()
            return [
                {
                    "compile_run_id": row.compile_run_id,
                    "source_snapshot_id": row.source_snapshot_id,
                    "source_block_id": row.source_block_id,
                    "declaration_id": row.declaration_id,
                    "role": row.role,
                }
                for row in rows
            ]

    # --------------------------------------------------------- dependencies
    def add_dependency(
        self,
        experiment_id: str,
        manifest_version: int,
        name: str,
        *,
        version_spec: str | None = None,
        kind: str = "python_package",
    ) -> None:
        with self.handle.session() as session:
            session.add(
                ExperimentDependencyModel(
                    id=uuid.uuid4().hex,
                    experiment_id=experiment_id,
                    manifest_version=manifest_version,
                    dependency_name=name,
                    version_spec=version_spec,
                    kind=kind,
                    created_at=_now(),
                )
            )

    def dependencies_for_experiment(self, experiment_id: str) -> list[dict[str, Any]]:
        with self.handle.session() as session:
            rows = session.scalars(
                select(ExperimentDependencyModel)
                .where(ExperimentDependencyModel.experiment_id == experiment_id)
                .order_by(ExperimentDependencyModel.manifest_version, ExperimentDependencyModel.dependency_name)
            ).all()
            return [
                {
                    "manifest_version": row.manifest_version,
                    "name": row.dependency_name,
                    "version_spec": row.version_spec,
                    "kind": row.kind,
                }
                for row in rows
            ]

    # ----------------------------------------------------- external repos
    def add_external_repository(
        self,
        experiment_id: str,
        manifest_version: int,
        repository_url: str,
        *,
        commit_sha: str | None = None,
        license_id: str | None = None,
        license_review_required: bool = True,
        status: str = "REGISTERED",
        risk: str = "LOW",
    ) -> None:
        with self.handle.session() as session:
            session.add(
                ExperimentExternalRepositoryModel(
                    id=uuid.uuid4().hex,
                    experiment_id=experiment_id,
                    manifest_version=manifest_version,
                    repository_url=repository_url,
                    commit_sha=commit_sha,
                    license_id=license_id,
                    license_review_required=license_review_required,
                    status=status,
                    risk=risk,
                    created_at=_now(),
                )
            )

    def external_repositories_for_experiment(
        self, experiment_id: str
    ) -> list[dict[str, Any]]:
        with self.handle.session() as session:
            rows = session.scalars(
                select(ExperimentExternalRepositoryModel).where(
                    ExperimentExternalRepositoryModel.experiment_id == experiment_id
                )
            ).all()
            return [
                {
                    "manifest_version": row.manifest_version,
                    "repository_url": row.repository_url,
                    "commit_sha": row.commit_sha,
                    "license_id": row.license_id,
                    "license_review_required": row.license_review_required,
                    "status": row.status,
                    "risk": row.risk,
                }
                for row in rows
            ]

    # ---------------------------------------------------------------- reviews
    def record_review(
        self,
        *,
        decision: str,
        reviewer_id: str,
        reason: str,
        reviewer_type: str = "HUMAN",
        experiment_id: str | None = None,
        candidate_id: str | None = None,
        rule_id: str | None = None,
    ) -> None:
        with self.handle.session() as session:
            session.add(
                ExperimentReviewModel(
                    id=uuid.uuid4().hex,
                    experiment_id=experiment_id,
                    candidate_id=candidate_id,
                    decision=decision,
                    reviewer_type=reviewer_type,
                    reviewer_id=reviewer_id,
                    reason=reason,
                    rule_id=rule_id,
                    created_at=_now(),
                )
            )

    def reviews(self, experiment_id: str | None = None) -> list[dict[str, Any]]:
        with self.handle.session() as session:
            query = select(ExperimentReviewModel).order_by(
                ExperimentReviewModel.created_at.desc()
            )
            if experiment_id:
                query = query.where(ExperimentReviewModel.experiment_id == experiment_id)
            rows = session.scalars(query).all()
            return [
                {
                    "id": row.id,
                    "experiment_id": row.experiment_id,
                    "candidate_id": row.candidate_id,
                    "decision": row.decision,
                    "reviewer_type": row.reviewer_type,
                    "reviewer_id": row.reviewer_id,
                    "reason": row.reason,
                    "rule_id": row.rule_id,
                    "created_at": row.created_at,
                }
                for row in rows
            ]

    # ------------------------------------------------------------- approvals
    def create_approval(self, approval: ApprovalRecord) -> None:
        with self.handle.session() as session:
            session.add(
                ExperimentApprovalModel(
                    id=approval.approval_id,
                    experiment_id=approval.experiment_id,
                    manifest_version=approval.manifest_version,
                    operation=approval.operation.value,
                    scope=approval.scope,
                    decision=approval.decision.value,
                    reason=approval.reason,
                    approver=approval.approver,
                    requested_at=approval.requested_at,
                    approved_at=approval.approved_at,
                    expires_at=approval.expires_at,
                )
            )

    def update_approval(
        self,
        approval_id: str,
        *,
        decision: ApprovalDecision,
        reason: str,
        approved_at: datetime,
    ) -> None:
        with self.handle.session() as session:
            session.execute(
                update(ExperimentApprovalModel)
                .where(ExperimentApprovalModel.id == approval_id)
                .values(
                    decision=decision.value,
                    reason=reason,
                    approved_at=approved_at,
                )
            )

    def get_approval(self, approval_id: str) -> ApprovalRecord | None:
        with self.handle.session() as session:
            row = session.get(ExperimentApprovalModel, approval_id)
            if row is None:
                return None
            return ApprovalRecord(
                approval_id=row.id,
                experiment_id=row.experiment_id,
                manifest_version=row.manifest_version,
                operation=ApprovalOperation(row.operation),
                scope=row.scope,
                requested_at=row.requested_at,
                decision=ApprovalDecision(row.decision),
                approved_at=row.approved_at,
                reason=row.reason,
                expires_at=row.expires_at,
                approver=row.approver,
            )

    def approvals_for_experiment(
        self, experiment_id: str, *, operation: str | None = None
    ) -> list[ApprovalRecord]:
        with self.handle.session() as session:
            query = select(ExperimentApprovalModel).where(
                ExperimentApprovalModel.experiment_id == experiment_id
            )
            if operation:
                query = query.where(ExperimentApprovalModel.operation == operation)
            rows = session.scalars(query).all()
            return [
                ApprovalRecord(
                    approval_id=row.id,
                    experiment_id=row.experiment_id,
                    manifest_version=row.manifest_version,
                    operation=ApprovalOperation(row.operation),
                    scope=row.scope,
                    requested_at=row.requested_at,
                    decision=ApprovalDecision(row.decision),
                    approved_at=row.approved_at,
                    reason=row.reason,
                    expires_at=row.expires_at,
                    approver=row.approver,
                )
                for row in rows
            ]

    # ---------------------------------------------------------- environments
    def upsert_environment(self, fingerprint: EnvironmentFingerprint) -> str:
        fingerprint_hash = fingerprint.fingerprint_hash or fingerprint.compute_hash()
        with self.handle.session() as session:
            existing = session.scalar(
                select(ExperimentEnvironmentModel).where(
                    ExperimentEnvironmentModel.fingerprint_hash == fingerprint_hash
                )
            )
            if existing is not None:
                return existing.id
            env_id = uuid.uuid4().hex
            session.add(
                ExperimentEnvironmentModel(
                    id=env_id,
                    environment_id=f"ENV-{fingerprint_hash[:12]}",
                    fingerprint=_dumps(fingerprint.to_dict()),
                    fingerprint_hash=fingerprint_hash,
                    created_at=_now(),
                )
            )
            return env_id

    def get_environment(self, environment_id: str) -> EnvironmentFingerprint | None:
        with self.handle.session() as session:
            row = session.get(ExperimentEnvironmentModel, environment_id)
            if row is None:
                return None
            return EnvironmentFingerprint(**_loads(row.fingerprint, {}))

    # ----------------------------------------------------------------- runs
    def create_run(self, run: ExperimentRun) -> None:
        with self.handle.session() as session:
            env_id = None
            if run.environment_fingerprint is not None:
                env_id = self.upsert_environment(run.environment_fingerprint)
            session.add(
                ExperimentRunModel(
                    id=run.run_id,
                    experiment_id=run.experiment_id,
                    manifest_version=run.manifest_version,
                    source_snapshot_id=run.source_snapshot_id,
                    source_commit=run.source_commit,
                    runner_id=run.runner_id,
                    runner_version=run.runner_version,
                    harness_version=run.harness_version,
                    workspace_id=run.workspace_id,
                    approval_ids=_dumps(run.approval_ids),
                    environment_id=env_id,
                    status=run.status.value,
                    started_at=run.started_at,
                    completed_at=run.completed_at,
                    exit_code=run.exit_code,
                    termination_reason=run.termination_reason,
                    resource_usage=_dumps(run.resource_usage),
                    error=run.error,
                    stdout_artifact=run.stdout_artifact,
                    stderr_artifact=run.stderr_artifact,
                    created_at=_now(),
                )
            )

    def get_run(self, run_id: str) -> ExperimentRun | None:
        with self.handle.session() as session:
            row = session.get(ExperimentRunModel, run_id)
            return _run_from_model(row, self) if row else None

    def list_runs(self, experiment_id: str) -> list[ExperimentRun]:
        with self.handle.session() as session:
            rows = session.scalars(
                select(ExperimentRunModel)
                .where(ExperimentRunModel.experiment_id == experiment_id)
                .order_by(ExperimentRunModel.created_at)
            ).all()
            return [_run_from_model(row, self) for row in rows]

    def update_run_status(
        self,
        run_id: str,
        status: RunStatus,
        *,
        started_at: datetime | None = None,
        completed_at: datetime | None = None,
        exit_code: int | None = None,
        termination_reason: str | None = None,
        resource_usage: dict[str, Any] | None = None,
        error: str | None = None,
        stdout_artifact: str | None = None,
        stderr_artifact: str | None = None,
    ) -> None:
        with self.handle.session() as session:
            row = session.get(ExperimentRunModel, run_id)
            if row is None:
                raise OperationNotAllowedError(
                    ErrorCode.OP_NOT_ALLOWED, f"unknown run {run_id}"
                )
            current = RunStatus(row.status)
            if current in TERMINAL_RUN_STATUSES:
                raise OperationNotAllowedError(
                    ErrorCode.OP_NOT_ALLOWED,
                    f"run {run_id} is immutable (terminal status {current.value})",
                    details={"run_id": run_id},
                )
            values: dict[str, Any] = {"status": status.value}
            if started_at is not None:
                values["started_at"] = started_at
            if completed_at is not None:
                values["completed_at"] = completed_at
            if exit_code is not None:
                values["exit_code"] = exit_code
            if termination_reason is not None:
                values["termination_reason"] = termination_reason
            if resource_usage is not None:
                values["resource_usage"] = _dumps(resource_usage)
            if error is not None:
                values["error"] = error
            if stdout_artifact is not None:
                values["stdout_artifact"] = stdout_artifact
            if stderr_artifact is not None:
                values["stderr_artifact"] = stderr_artifact
            session.execute(
                update(ExperimentRunModel).where(ExperimentRunModel.id == run_id).values(**values)
            )

    # --------------------------------------------------------------- results
    def persist_result(
        self,
        result: ResultRecord,
        *,
        metrics: list[MetricResult],
        gate_results: list[GateResult],
        artifacts: list[ArtifactRecord],
    ) -> None:
        """Persist a run result atomically (run must already be terminal)."""
        with self.handle.session() as session:
            env_id = None
            env_hash = result.environment.fingerprint_hash or result.environment.compute_hash()
            existing_env = session.scalar(
                select(ExperimentEnvironmentModel).where(
                    ExperimentEnvironmentModel.fingerprint_hash == env_hash
                )
            )
            if existing_env is not None:
                env_id = existing_env.id
            else:
                env_id = uuid.uuid4().hex
                session.add(
                    ExperimentEnvironmentModel(
                        id=env_id,
                        environment_id=f"ENV-{env_hash[:12]}",
                        fingerprint=_dumps(result.environment.to_dict()),
                        fingerprint_hash=env_hash,
                        created_at=_now(),
                    )
                )
            session.add(
                ExperimentResultModel(
                    id=result.result_id,
                    run_id=result.run_id,
                    experiment_id=result.experiment_id,
                    status=result.status.value,
                    environment_id=env_id,
                    runner_version=result.runner_version,
                    started_at=result.started_at,
                    finished_at=result.finished_at,
                    exit_code=result.exit_code,
                    summary=result.summary,
                    supersedes_result_id=result.supersedes_result_id,
                    review_status=result.review_status,
                    created_at=_now(),
                )
            )
            session.flush()  # materialize the result row before dependent rows
            for metric in metrics:
                session.add(
                    ExperimentMetricModel(
                        id=uuid.uuid4().hex,
                        run_id=result.run_id,
                        result_id=result.result_id,
                        metric_id=metric.metric_id,
                        name=metric.name,
                        value=_dumps(metric.value),
                        unit=metric.unit,
                        aggregation=metric.aggregation,
                        source=metric.source,
                        collector=metric.collector,
                        validity=metric.validity,
                    )
                )
            for gate in gate_results:
                session.add(
                    ExperimentGateResultModel(
                        id=uuid.uuid4().hex,
                        run_id=result.run_id,
                        result_id=result.result_id,
                        gate_id=gate.gate_id,
                        metric_id=gate.metric_id,
                        operator=gate.operator,
                        expected=_dumps(gate.expected),
                        actual=_dumps(gate.actual),
                        passed=gate.passed,
                        blocking=gate.blocking,
                        reason=gate.reason,
                    )
                )
            for artifact in artifacts:
                session.add(
                    ExperimentArtifactModel(
                        id=uuid.uuid4().hex,
                        run_id=result.run_id,
                        result_id=result.result_id,
                        artifact_id=artifact.artifact_id,
                        artifact_type=artifact.artifact_type.value,
                        filename=artifact.filename,
                        mime=artifact.mime,
                        size=artifact.size,
                        sha256=artifact.sha256,
                        generated_at=artifact.generated_at,
                        producer=artifact.producer,
                        sensitive=artifact.sensitive,
                        retention=artifact.retention,
                        local_path=artifact.local_path,
                        complete=artifact.complete,
                    )
                )

    def get_result(self, result_id: str) -> ResultRecord | None:
        with self.handle.session() as session:
            row = session.get(ExperimentResultModel, result_id)
            if row is None:
                return None
            return _result_from_model(row, session)

    def result_for_run(self, run_id: str) -> ResultRecord | None:
        with self.handle.session() as session:
            row = session.scalar(
                select(ExperimentResultModel).where(ExperimentResultModel.run_id == run_id)
            )
            return _result_from_model(row, session) if row else None

    def list_results(self, experiment_id: str) -> list[ResultRecord]:
        with self.handle.session() as session:
            rows = session.scalars(
                select(ExperimentResultModel)
                .where(ExperimentResultModel.experiment_id == experiment_id)
                .order_by(ExperimentResultModel.finished_at)
            ).all()
            return [_result_from_model(row, session) for row in rows]

    def update_result_review_status(self, result_id: str, review_status: str) -> None:
        with self.handle.session() as session:
            session.execute(
                update(ExperimentResultModel)
                .where(ExperimentResultModel.id == result_id)
                .values(review_status=review_status)
            )

    def gate_results_for_run(self, run_id: str) -> list[dict[str, Any]]:
        with self.handle.session() as session:
            rows = session.scalars(
                select(ExperimentGateResultModel).where(
                    ExperimentGateResultModel.run_id == run_id
                )
            ).all()
            return [_gate_result_dict(row) for row in rows]

    def artifacts_for_run(self, run_id: str) -> list[dict[str, Any]]:
        with self.handle.session() as session:
            rows = session.scalars(
                select(ExperimentArtifactModel).where(
                    ExperimentArtifactModel.run_id == run_id
                )
            ).all()
            return [
                {
                    "artifact_id": row.artifact_id,
                    "artifact_type": row.artifact_type,
                    "filename": row.filename,
                    "mime": row.mime,
                    "size": row.size,
                    "sha256": row.sha256,
                    "producer": row.producer,
                    "sensitive": row.sensitive,
                    "retention": row.retention,
                    "local_path": row.local_path,
                    "complete": row.complete,
                }
                for row in rows
            ]

    def metrics_for_run(self, run_id: str) -> list[dict[str, Any]]:
        with self.handle.session() as session:
            rows = session.scalars(
                select(ExperimentMetricModel).where(ExperimentMetricModel.run_id == run_id)
            ).all()
            return [
                {
                    "metric_id": row.metric_id,
                    "name": row.name,
                    "value": _loads(row.value, None),
                    "unit": row.unit,
                    "aggregation": row.aggregation,
                    "source": row.source,
                    "collector": row.collector,
                    "validity": row.validity,
                }
                for row in rows
            ]

    # ---------------------------------------------------------- diagnostics
    def add_diagnostic(
        self,
        *,
        level: str,
        code: str,
        message: str,
        run_id: str | None = None,
        experiment_id: str | None = None,
        meta: dict[str, Any] | None = None,
    ) -> None:
        with self.handle.session() as session:
            session.add(
                ExperimentDiagnosticModel(
                    id=uuid.uuid4().hex,
                    run_id=run_id,
                    experiment_id=experiment_id,
                    level=level,
                    code=code,
                    message=message,
                    meta=_dumps(meta or {}),
                    created_at=_now(),
                )
            )

    def diagnostics(self, run_id: str) -> list[dict[str, Any]]:
        with self.handle.session() as session:
            rows = session.scalars(
                select(ExperimentDiagnosticModel)
                .where(ExperimentDiagnosticModel.run_id == run_id)
                .order_by(ExperimentDiagnosticModel.created_at)
            ).all()
            return [
                {
                    "id": row.id,
                    "level": row.level,
                    "code": row.code,
                    "message": row.message,
                    "meta": _loads(row.meta, {}),
                }
                for row in rows
            ]

    # ------------------------------------------------------------ runners
    def upsert_runner(self, registration: RunnerRegistration) -> None:
        with self.handle.session() as session:
            existing = session.get(RunnerRegistryModel, registration.runner_id)
            if existing is None:
                session.add(
                    RunnerRegistryModel(
                        runner_id=registration.runner_id,
                        runner_version=registration.runner_version,
                        description=registration.description,
                        enabled=registration.enabled,
                        execution_modes=_dumps(registration.execution_modes),
                        risk_levels=_dumps(registration.risk_levels),
                        config=_dumps(registration.config),
                        updated_at=_now(),
                    )
                )
            else:
                session.execute(
                    update(RunnerRegistryModel)
                    .where(RunnerRegistryModel.runner_id == registration.runner_id)
                    .values(
                        runner_version=registration.runner_version,
                        description=registration.description,
                        enabled=registration.enabled,
                        execution_modes=_dumps(registration.execution_modes),
                        risk_levels=_dumps(registration.risk_levels),
                        config=_dumps(registration.config),
                        updated_at=_now(),
                    )
                )

    def list_runners(self) -> list[RunnerRegistration]:
        with self.handle.session() as session:
            rows = session.scalars(
                select(RunnerRegistryModel).order_by(RunnerRegistryModel.runner_id)
            ).all()
            return [
                RunnerRegistration(
                    runner_id=row.runner_id,
                    runner_version=row.runner_version,
                    description=row.description,
                    enabled=row.enabled,
                    execution_modes=_loads(row.execution_modes, []),
                    risk_levels=_loads(row.risk_levels, []),
                    config=_loads(row.config, {}),
                )
                for row in rows
            ]

    def source_id_for_snapshot(self, snapshot_id: str) -> str | None:
        with self.handle.session() as session:
            row = session.scalar(
                select(SourceSnapshotModel).where(SourceSnapshotModel.id == snapshot_id)
            )
            return row.source_id if row else None


def _candidate_from_model(row: ExperimentCandidateModel) -> ExperimentCandidate:
    upstream = _loads(row.upstream, None)
    return ExperimentCandidate(
        candidate_id=row.id,
        experiment_id=row.experiment_id,
        compile_run_id=row.compile_run_id,
        source_snapshot_id=row.source_snapshot_id,
        source_file=row.source_file,
        title=row.title,
        chapter=row.chapter,
        experiment_number=row.experiment_number,
        declaration_block_ids=_loads(row.declaration_block_ids, []),
        purpose=row.purpose,
        steps=_loads(row.steps, []),
        metrics=_loads(row.metrics, []),
        gates=_loads(row.gates, []),
        environment_notes=_loads(row.environment_notes, []),
        external_repository=row.external_repository,
        external_commit=row.external_commit,
        missing_fields=_loads(row.missing_fields, []),
        registry_status=RegistryStatus(row.registry_status),
        risk_level=RiskLevel(row.risk_level),
        dedup_key=row.dedup_key,
        created_at=row.created_at,
        upstream=(
            UpstreamStatusRecord(
                experiment_id=row.experiment_id,
                upstream_declared_status=upstream.get("upstream_declared_status"),
                upstream_status_raw=str(upstream.get("upstream_status_raw", "")),
                upstream_status_source=str(upstream.get("upstream_status_source", "")),
                aes_registry_status=RegistryStatus(
                    upstream.get("aes_registry_status", "CANDIDATE")
                ),
                aes_preparation_status=PreparationStatus(
                    upstream.get("aes_preparation_status", "NOT_PREPARED")
                ),
                aes_latest_result=(
                    ResultStatus(upstream["aes_latest_result"])
                    if upstream.get("aes_latest_result")
                    else None
                ),
                import_kind=UpstreamImportKind(upstream.get("import_kind", "DIRECT")),
                mapping_rule_id=upstream.get("mapping_rule_id"),
                confidence=float(upstream.get("confidence", 0.0)),
            )
            if upstream
            else None
        ),
    )


def _experiment_from_model(row: ExperimentModel) -> RegisteredExperiment:
    return RegisteredExperiment(
        experiment_id=row.id,
        current_version=0,
        title=row.title,
        chapter=row.chapter,
        source_snapshot_id=row.source_snapshot_id,
        source_path=row.source_path,
        experiment_type=ExperimentType(row.experiment_type),
        registry_status=RegistryStatus(row.registry_status),
        preparation_status=PreparationStatus(row.preparation_status),
        risk_level=RiskLevel(row.risk_level),
        upstream_declared_status=row.upstream_declared_status,
        upstream_status_raw=row.upstream_status_raw,
        latest_result=ResultStatus(row.latest_result) if row.latest_result else None,
        content_hash=row.content_hash,
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


def _run_from_model(row: ExperimentRunModel, repo: ExperimentRepository) -> ExperimentRun:
    fingerprint = None
    if row.environment_id:
        fingerprint = repo.get_environment(row.environment_id)
    return ExperimentRun(
        run_id=row.id,
        experiment_id=row.experiment_id,
        manifest_version=row.manifest_version,
        source_snapshot_id=row.source_snapshot_id,
        source_commit=row.source_commit,
        runner_id=row.runner_id,
        runner_version=row.runner_version,
        harness_version=row.harness_version,
        workspace_id=row.workspace_id,
        approval_ids=_loads(row.approval_ids, []),
        environment_fingerprint=fingerprint,
        status=RunStatus(row.status),
        started_at=row.started_at,
        completed_at=row.completed_at,
        exit_code=row.exit_code,
        termination_reason=row.termination_reason,
        resource_usage=_loads(row.resource_usage, {}),
        error=row.error,
        stdout_artifact=row.stdout_artifact,
        stderr_artifact=row.stderr_artifact,
    )


def _result_from_model(row: ExperimentResultModel, session: Any) -> ResultRecord:
    environment = EnvironmentFingerprint(
        os="unknown", python_version="unknown", architecture="unknown"
    )
    env_row = (
        session.get(ExperimentEnvironmentModel, row.environment_id) if row.environment_id else None
    )
    if env_row is not None:
        environment = EnvironmentFingerprint(**_loads(env_row.fingerprint, {}))
    metric_rows = session.scalars(
        select(ExperimentMetricModel).where(ExperimentMetricModel.run_id == row.run_id)
    ).all()
    gate_rows = session.scalars(
        select(ExperimentGateResultModel).where(ExperimentGateResultModel.run_id == row.run_id)
    ).all()
    artifact_rows = session.scalars(
        select(ExperimentArtifactModel).where(ExperimentArtifactModel.run_id == row.run_id)
    ).all()
    metrics = [
        MetricResult(
            metric_id=m.metric_id,
            name=m.name,
            value=_loads(m.value, None),
            unit=m.unit,
            aggregation=m.aggregation,
            source=m.source,
            collector=m.collector,
            validity=m.validity,
        )
        for m in metric_rows
    ]
    gate_results = [GateResult(
        gate_id=g.gate_id,
        metric_id=g.metric_id,
        operator=g.operator,
        expected=_loads(g.expected, None),
        actual=_loads(g.actual, None),
        passed=g.passed,
        blocking=g.blocking,
        reason=g.reason,
    ) for g in gate_rows]
    artifacts = [
        ArtifactRecord(
            artifact_id=a.artifact_id,
            run_id=a.run_id,
            artifact_type=ArtifactType(a.artifact_type),
            filename=a.filename,
            mime=a.mime,
            size=a.size,
            sha256=a.sha256,
            generated_at=a.generated_at,
            producer=a.producer,
            sensitive=a.sensitive,
            retention=a.retention,
            local_path=a.local_path,
            complete=a.complete,
        )
        for a in artifact_rows
    ]
    return ResultRecord(
        result_id=row.id,
        experiment_id=row.experiment_id,
        run_id=row.run_id,
        status=ResultStatus(row.status),
        gate_results=gate_results,
        metrics=metrics,
        artifacts=artifacts,
        environment=environment,
        started_at=row.started_at,
        finished_at=row.finished_at,
        runner_version=row.runner_version,
        exit_code=row.exit_code,
        summary=row.summary,
        supersedes_result_id=row.supersedes_result_id,
        review_status=row.review_status,
    )


def _gate_result_dict(row: ExperimentGateResultModel) -> dict[str, Any]:
    return {
        "gate_id": row.gate_id,
        "metric_id": row.metric_id,
        "operator": row.operator,
        "expected": _loads(row.expected, None),
        "actual": _loads(row.actual, None),
        "passed": row.passed,
        "blocking": row.blocking,
        "reason": row.reason,
    }
