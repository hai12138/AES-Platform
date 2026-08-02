"""Persistence for the S9 evaluation subsystem."""

from __future__ import annotations

import json
from datetime import datetime
from typing import Any

from sqlalchemy import delete, select

from aes_evaluation.model.types import (
    EvaluationDataset,
    GateResult,
    MetricSample,
    RuntimeFinding,
    Score,
    SemanticReviewResult,
    TraceEvent,
)
from aes_evaluation.storage.models import (
    EvaluationApprovalModel,
    EvaluationArtifactModel,
    EvaluationCaseModel,
    EvaluationCaseRunModel,
    EvaluationComparisonModel,
    EvaluationDatasetModel,
    EvaluationDatasetVersionModel,
    EvaluationDiagnosticModel,
    EvaluationEnvironmentModel,
    EvaluationGateResultModel,
    EvaluationMetricModel,
    EvaluationReportModel,
    EvaluationRetrievalEventModel,
    EvaluationRunModel,
    EvaluationScoreModel,
    EvaluationStateSnapshotModel,
    EvaluationToolCallModel,
    EvaluationTraceEventModel,
    RuntimeAdapterRegistryModel,
    RuntimeConfigurationModel,
    RuntimeFindingModel,
    SemanticReviewModel,
)
from aes_evaluation.util import stable_hash
from aes_storage.engine import StorageHandle


def _now() -> datetime:
    return datetime.now().astimezone().replace(tzinfo=None)


def _dumps(data: Any) -> str:
    return json.dumps(data, ensure_ascii=False, sort_keys=True)


def _loads(value: str | None, default: Any) -> Any:
    if not value:
        return default
    try:
        return json.loads(value)
    except json.JSONDecodeError:
        return default


class EvaluationRepository:
    def __init__(self, handle: StorageHandle) -> None:
        self.handle = handle

    # ---- datasets --------------------------------------------------------
    def save_dataset(self, dataset: EvaluationDataset) -> None:
        with self.handle.session() as session:
            existing = session.get(EvaluationDatasetModel, dataset.dataset_id)
            now = _now()
            if existing is None:
                session.add(
                    EvaluationDatasetModel(
                        id=dataset.dataset_id,
                        dataset_id=dataset.dataset_id,
                        title=dataset.title,
                        current_version=dataset.version,
                        description=dataset.description,
                        content_hash=dataset.content_hash,
                        created_at=now,
                    )
                )
            else:
                existing.current_version = dataset.version
                existing.content_hash = dataset.content_hash
            session.flush()
            version_row = session.scalar(
                select(EvaluationDatasetVersionModel).where(
                    EvaluationDatasetVersionModel.dataset_id == dataset.dataset_id,
                    EvaluationDatasetVersionModel.version == dataset.version,
                )
            )
            if version_row is None:
                session.add(
                    EvaluationDatasetVersionModel(
                        id=f"dv-{dataset.dataset_id}-{dataset.version}",
                        dataset_id=dataset.dataset_id,
                        version=dataset.version,
                        payload=_dumps(_dataset_payload(dataset)),
                        content_hash=dataset.content_hash,
                        created_at=now,
                    )
                )
            session.execute(
                delete(EvaluationCaseModel).where(
                    EvaluationCaseModel.dataset_id == dataset.dataset_id,
                    EvaluationCaseModel.version == dataset.version,
                )
            )
            for index, case in enumerate(dataset.cases):
                session.add(
                    EvaluationCaseModel(
                        id=f"ec-{dataset.dataset_id}-{dataset.version}-{index}",
                        dataset_id=dataset.dataset_id,
                        version=dataset.version,
                        case_id=case.case_id,
                        title=case.title,
                        category=case.category.value,
                        payload=_dumps(_case_payload(case)),
                    )
                )

    def get_dataset(self, dataset_id: str, version: str = "") -> EvaluationDataset | None:
        with self.handle.session() as session:
            row = session.get(EvaluationDatasetModel, dataset_id)
            if row is None:
                return None
            version = version or row.current_version
            version_row = session.scalar(
                select(EvaluationDatasetVersionModel).where(
                    EvaluationDatasetVersionModel.dataset_id == dataset_id,
                    EvaluationDatasetVersionModel.version == version,
                )
            )
            if version_row is None:
                return None
            payload = _loads(version_row.payload, {})
            cases: list[Any] = []
            for case_row in session.scalars(
                select(EvaluationCaseModel).where(
                    EvaluationCaseModel.dataset_id == dataset_id,
                    EvaluationCaseModel.version == version,
                ).order_by(EvaluationCaseModel.id)
            ).all():
                cases.append(_case_from_payload(case_row.case_id, _loads(case_row.payload, {})))
            return _dataset_from_payload(dataset_id, payload, cases)

    def list_datasets(self) -> list[dict[str, Any]]:
        with self.handle.session() as session:
            rows = session.scalars(
                select(EvaluationDatasetModel).order_by(EvaluationDatasetModel.dataset_id)
            ).all()
            return [
                {
                    "dataset_id": row.dataset_id,
                    "title": row.title,
                    "current_version": row.current_version,
                    "content_hash": row.content_hash,
                }
                for row in rows
            ]

    # ---- approvals -------------------------------------------------------
    def save_approval(self, record: dict[str, Any]) -> None:
        with self.handle.session() as session:
            session.add(
                EvaluationApprovalModel(
                    id=record["approval_id"],
                    approval_id=record["approval_id"],
                    plan_id=record["plan_id"],
                    project_id=record["project_id"],
                    project_fingerprint=record["project_fingerprint"],
                    dataset_id=record["dataset_id"],
                    dataset_version=record["dataset_version"],
                    runtime_config_version=record["runtime_config_version"],
                    operation=record["operation"],
                    scope=_dumps(record["scope"]),
                    status=record["status"],
                    requested_by=record["requested_by"],
                    requested_at=record["requested_at"],
                    approved_at=record["approved_at"],
                    expires_at=record["expires_at"],
                    decision=record["decision"],
                    reason=record["reason"],
                    approved_by=record.get("approved_by", ""),
                )
            )

    def get_approval(self, approval_id: str) -> dict[str, Any] | None:
        with self.handle.session() as session:
            row = session.get(EvaluationApprovalModel, approval_id)
            if row is None:
                return None
            return {
                "approval_id": row.approval_id,
                "plan_id": row.plan_id,
                "project_id": row.project_id,
                "project_fingerprint": row.project_fingerprint,
                "dataset_id": row.dataset_id,
                "dataset_version": row.dataset_version,
                "runtime_config_version": row.runtime_config_version,
                "operation": row.operation,
                "scope": _loads(row.scope, []),
                "status": row.status,
                "requested_by": row.requested_by,
                "requested_at": row.requested_at,
                "approved_at": row.approved_at,
                "expires_at": row.expires_at,
                "decision": row.decision,
                "reason": row.reason,
                "approved_by": row.approved_by,
            }

    def update_approval(self, record: dict[str, Any]) -> None:
        with self.handle.session() as session:
            row = session.get(EvaluationApprovalModel, record["approval_id"])
            if row is None:
                return
            row.status = record["status"]
            row.approved_at = record.get("approved_at")
            row.expires_at = record["expires_at"]
            row.decision = record["decision"]
            row.reason = record["reason"]
            row.approved_by = record.get("approved_by", "")

    # ---- environments / configs -------------------------------------------
    def save_environment(self, environment: dict[str, Any]) -> None:
        with self.handle.session() as session:
            existing = session.get(
                EvaluationEnvironmentModel,
                f"env-{environment['environment_fingerprint']}",
            )
            if existing is None:
                session.add(
                    EvaluationEnvironmentModel(
                        id=f"env-{environment['environment_fingerprint']}",
                        environment_fingerprint=environment["environment_fingerprint"],
                        execution_mode=environment["execution_mode"],
                        os=environment["os"],
                        python_version=environment["python_version"],
                        isolation_limited=environment["isolation_limited"],
                        created_at=_now(),
                    )
                )

    def save_runtime_config(self, config: dict[str, Any]) -> None:
        with self.handle.session() as session:
            existing = session.get(
                RuntimeConfigurationModel, f"rc-{config['config_version']}"
            )
            if existing is None:
                session.add(
                    RuntimeConfigurationModel(
                        id=f"rc-{config['config_version']}",
                        config_version=config["config_version"],
                        payload=_dumps(config["payload"]),
                        created_at=_now(),
                    )
                )

    def get_runtime_config(self, config_version: str) -> dict[str, Any] | None:
        with self.handle.session() as session:
            row = session.get(RuntimeConfigurationModel, f"rc-{config_version}")
            if row is None:
                return None
            return _loads(row.payload, {})

    def save_adapter_registry(self, adapters: list[dict[str, Any]]) -> None:
        with self.handle.session() as session:
            for adapter in adapters:
                existing = session.get(
                    RuntimeAdapterRegistryModel,
                    f"ar-{adapter['adapter_id']}-{adapter['version']}",
                )
                if existing is None:
                    session.add(
                        RuntimeAdapterRegistryModel(
                            id=f"ar-{adapter['adapter_id']}-{adapter['version']}",
                            adapter_id=adapter["adapter_id"],
                            version=adapter["version"],
                            manifest=_dumps(adapter),
                            created_at=_now(),
                        )
                    )

    # ---- runs ------------------------------------------------------------
    def save_run(self, run: dict[str, Any], *, fresh: bool = True) -> None:
        with self.handle.session() as session:
            existing = session.get(EvaluationRunModel, run["evaluation_run_id"])
            if existing is not None:
                return  # immutable run; never overwrite
            session.add(
                EvaluationRunModel(
                    id=run["evaluation_run_id"],
                    evaluation_run_id=run["evaluation_run_id"],
                    project_id=run["project_id"],
                    project_fingerprint=run["project_fingerprint"],
                    standard_snapshot=run["standard_snapshot"],
                    profile_snapshots=_dumps(run.get("profile_snapshots", [])),
                    dataset_id=run["dataset_id"],
                    dataset_version=run["dataset_version"],
                    runtime_config_version=run["runtime_config_version"],
                    runtime_adapter=run["runtime_adapter"],
                    approval_ids=_dumps(run.get("approval_ids", [])),
                    environment_fingerprint=run.get("environment_fingerprint", ""),
                    started_at=run["started_at"],
                    completed_at=run.get("completed_at"),
                    status=run.get("status", "RUNNING"),
                    case_counts=_dumps(run.get("case_counts", {})),
                    gate_summary=_dumps(run.get("gate_summary", {})),
                    artifact_refs=_dumps(run.get("artifact_refs", [])),
                    trace_completeness=run.get("trace_completeness", 0.0),
                    deterministic_score=run.get("deterministic_score", 0.0),
                    semantic_review_summary=_dumps(run.get("semantic_review_summary", {})),
                    content_hash=run["content_hash"],
                )
            )

    def get_run(self, evaluation_run_id: str) -> dict[str, Any] | None:
        with self.handle.session() as session:
            row = session.get(EvaluationRunModel, evaluation_run_id)
            if row is None:
                return None
            return {
                "evaluation_run_id": row.evaluation_run_id,
                "project_id": row.project_id,
                "project_fingerprint": row.project_fingerprint,
                "standard_snapshot": row.standard_snapshot,
                "profile_snapshots": _loads(row.profile_snapshots, []),
                "dataset_id": row.dataset_id,
                "dataset_version": row.dataset_version,
                "runtime_config_version": row.runtime_config_version,
                "runtime_adapter": row.runtime_adapter,
                "approval_ids": _loads(row.approval_ids, []),
                "environment_fingerprint": row.environment_fingerprint,
                "started_at": row.started_at,
                "completed_at": row.completed_at,
                "status": row.status,
                "case_counts": _loads(row.case_counts, {}),
                "gate_summary": _loads(row.gate_summary, {}),
                "artifact_refs": _loads(row.artifact_refs, []),
                "trace_completeness": row.trace_completeness,
                "deterministic_score": row.deterministic_score,
                "semantic_review_summary": _loads(row.semantic_review_summary, {}),
                "content_hash": row.content_hash,
            }

    def update_run_status(self, evaluation_run_id: str, status: str) -> None:
        with self.handle.session() as session:
            row = session.get(EvaluationRunModel, evaluation_run_id)
            if row is not None:
                row.status = status
                row.completed_at = _now()

    def update_run_summary(self, evaluation_run_id: str, summary: dict[str, Any]) -> None:
        with self.handle.session() as session:
            row = session.get(EvaluationRunModel, evaluation_run_id)
            if row is None:
                return
            row.case_counts = _dumps(summary.get("case_counts", {}))
            row.gate_summary = _dumps(summary.get("gate_summary", {}))
            row.trace_completeness = summary.get("trace_completeness", 0.0)
            row.deterministic_score = summary.get("deterministic_score", 0.0)
            row.semantic_review_summary = _dumps(
                summary.get("semantic_review_summary", {})
            )

    def list_runs(self, project_id: str = "") -> list[dict[str, Any]]:
        with self.handle.session() as session:
            query = select(EvaluationRunModel)
            if project_id:
                query = query.where(EvaluationRunModel.project_id == project_id)
            rows = session.scalars(query.order_by(EvaluationRunModel.started_at.desc())).all()
            return [
                {
                    "evaluation_run_id": row.evaluation_run_id,
                    "project_id": row.project_id,
                    "dataset_id": row.dataset_id,
                    "status": row.status,
                    "started_at": row.started_at,
                }
                for row in rows
            ]

    # ---- case runs -------------------------------------------------------
    def save_case_run(self, case_run: dict[str, Any]) -> None:
        with self.handle.session() as session:
            existing = session.get(EvaluationCaseRunModel, case_run["case_run_id"])
            if existing is not None:
                return
            session.add(
                EvaluationCaseRunModel(
                    id=case_run["case_run_id"],
                    evaluation_run_id=case_run["evaluation_run_id"],
                    case_run_id=case_run["case_run_id"],
                    case_id=case_run["case_id"],
                    category=case_run["category"],
                    status=case_run["status"],
                    exit_code=case_run.get("exit_code"),
                    started_at=case_run["started_at"],
                    completed_at=case_run.get("completed_at"),
                    duration_ms=case_run.get("duration_ms", 0.0),
                    trace_completeness=case_run.get("trace_completeness", 0.0),
                    observations=_dumps(case_run.get("observations", {})),
                    payload=_dumps(case_run.get("payload", {})),
                )
            )

    def get_case_run(self, case_run_id: str) -> dict[str, Any] | None:
        with self.handle.session() as session:
            row = session.get(EvaluationCaseRunModel, case_run_id)
            if row is None:
                return None
            return {
                "case_run_id": row.case_run_id,
                "evaluation_run_id": row.evaluation_run_id,
                "case_id": row.case_id,
                "category": row.category,
                "status": row.status,
                "exit_code": row.exit_code,
                "started_at": row.started_at,
                "completed_at": row.completed_at,
                "duration_ms": row.duration_ms,
                "trace_completeness": row.trace_completeness,
                "observations": _loads(row.observations, {}),
                "payload": _loads(row.payload, {}),
            }

    def list_case_runs(self, evaluation_run_id: str) -> list[dict[str, Any]]:
        with self.handle.session() as session:
            rows = session.scalars(
                select(EvaluationCaseRunModel)
                .where(EvaluationCaseRunModel.evaluation_run_id == evaluation_run_id)
                .order_by(EvaluationCaseRunModel.started_at)
            ).all()
            return [self.get_case_run(row.case_run_id) for row in rows if row is not None]  # type: ignore[list-item]

    # ---- traces / observations --------------------------------------------
    def save_trace_events(
        self, run_id: str, case_run_id: str, events: list[TraceEvent]
    ) -> None:
        with self.handle.session() as session:
            for event in events:
                session.add(
                    EvaluationTraceEventModel(
                        id=f"te-{case_run_id}-{event.sequence}",
                        evaluation_run_id=run_id,
                        case_run_id=case_run_id,
                        event_id=event.event_id,
                        sequence=event.sequence,
                        event_type=event.event_type.value,
                        actor=event.actor,
                        operation=event.operation,
                        input_summary=event.input_summary,
                        output_summary=event.output_summary,
                        duration_ms=event.duration_ms,
                        status=event.status,
                        correlation_id=event.correlation_id,
                        parent_event_id=event.parent_event_id,
                        artifact_refs=_dumps(event.artifact_refs),
                        redaction=event.redaction,
                        timestamp=event.timestamp,
                    )
                )

    def save_tool_calls(self, case_run_id: str, tool_calls: list[dict[str, Any]]) -> None:
        with self.handle.session() as session:
            for index, call in enumerate(tool_calls):
                session.add(
                    EvaluationToolCallModel(
                        id=f"tc-{case_run_id}-{index}",
                        case_run_id=case_run_id,
                        tool=str(call.get("tool", "")),
                        arguments=_dumps(call.get("arguments", {})),
                        result=str(call.get("result", "")),
                        retryable=call.get("retryable"),
                        duration_ms=float(call.get("duration_ms", 0.0)),
                    )
                )

    def save_retrievals(self, case_run_id: str, retrievals: list[dict[str, Any]]) -> None:
        with self.handle.session() as session:
            for index, retrieval in enumerate(retrievals):
                session.add(
                    EvaluationRetrievalEventModel(
                        id=f"re-{case_run_id}-{index}",
                        case_run_id=case_run_id,
                        query=str(retrieval.get("query", "")),
                        source=str(retrieval.get("source", "")),
                        score=retrieval.get("score"),
                    )
                )

    def save_state_snapshots(
        self, case_run_id: str, phases: list[tuple[str, dict[str, Any], str]]
    ) -> None:
        with self.handle.session() as session:
            for phase, state, state_hash in phases:
                session.add(
                    EvaluationStateSnapshotModel(
                        id=f"ss-{case_run_id}-{phase}",
                        case_run_id=case_run_id,
                        phase=phase,
                        state=_dumps(state),
                        state_hash=state_hash,
                    )
                )

    def save_metrics(self, case_run_id: str, metrics: list[MetricSample]) -> None:
        with self.handle.session() as session:
            for metric in metrics:
                session.add(
                    EvaluationMetricModel(
                        id=f"em-{case_run_id}-{metric.metric_id}",
                        case_run_id=case_run_id,
                        metric_id=metric.metric_id,
                        name=metric.name,
                        value=metric.value,
                        unit=metric.unit,
                        available=metric.available,
                        source=metric.source,
                    )
                )

    def save_scores(self, case_run_id: str, scores: list[Score]) -> None:
        with self.handle.session() as session:
            for score in scores:
                session.add(
                    EvaluationScoreModel(
                        id=f"es-{case_run_id}-{score.scorer_id}",
                        case_run_id=case_run_id,
                        scorer_id=score.scorer_id,
                        version=score.version,
                        score=score.score,
                        passed=score.passed,
                        evidence=score.evidence,
                        status=score.status,
                    )
                )

    def save_gate_results(self, case_run_id: str, gates: list[GateResult]) -> None:
        with self.handle.session() as session:
            for gate in gates:
                session.add(
                    EvaluationGateResultModel(
                        id=f"eg-{case_run_id}-{gate.gate_id}",
                        case_run_id=case_run_id,
                        gate_id=gate.gate_id,
                        gate_type=gate.gate_type.value,
                        metric_id=gate.metric_id,
                        passed=gate.passed,
                        blocking=gate.blocking,
                        reason=gate.reason,
                    )
                )

    def save_semantic_review(self, case_run_id: str, review: SemanticReviewResult) -> None:
        with self.handle.session() as session:
            session.add(
                SemanticReviewModel(
                    id=f"sr-{review.review_id}",
                    review_id=review.review_id,
                    case_run_id=case_run_id,
                    reviewer_provider=review.reviewer_provider,
                    model=review.model,
                    prompt_version=review.prompt_version,
                    rubric_version=review.rubric_version,
                    dimensions=_dumps(review.dimensions),
                    score=review.score,
                    confidence=review.confidence,
                    evidence_refs=_dumps(review.evidence_refs),
                    concerns=_dumps(review.concerns),
                    counterarguments=_dumps(review.counterarguments),
                    status=review.status.value,
                )
            )

    def save_runtime_findings(
        self, run_id: str, findings: list[RuntimeFinding]
    ) -> None:
        with self.handle.session() as session:
            for finding in findings:
                session.add(
                    RuntimeFindingModel(
                        id=f"rf-{run_id}-{finding.runtime_finding_id}",
                        evaluation_run_id=run_id,
                        runtime_finding_id=finding.runtime_finding_id,
                        case_run_id=finding.case_run_id,
                        rule_id=finding.rule_id,
                        rule_version=finding.rule_version,
                        status=finding.status.value,
                        severity=finding.severity,
                        confidence=finding.confidence,
                        title=finding.title,
                        message=finding.message,
                        trace_events=_dumps(finding.trace_events),
                        artifacts=_dumps(finding.artifacts),
                        metrics=_dumps(finding.metrics),
                        gate_results=_dumps(finding.gate_results),
                        risk=finding.risk,
                        remediation=finding.remediation,
                        detected_at=finding.detected_at,
                    )
                )

    def save_report(self, run_id: str, report_format: str, content: str) -> None:
        with self.handle.session() as session:
            session.execute(
                delete(EvaluationReportModel).where(
                    EvaluationReportModel.evaluation_run_id == run_id,
                    EvaluationReportModel.format == report_format,
                )
            )
            session.add(
                EvaluationReportModel(
                    id=f"er-{run_id}-{report_format}",
                    evaluation_run_id=run_id,
                    format=report_format,
                    content=content,
                    created_at=_now(),
                )
            )

    def save_comparison(
        self, old_run_id: str, new_run_id: str, payload: dict[str, Any]
    ) -> None:
        with self.handle.session() as session:
            session.add(
                EvaluationComparisonModel(
                    id=f"ec-{old_run_id}-{new_run_id}",
                    old_run_id=old_run_id,
                    new_run_id=new_run_id,
                    payload=_dumps(payload),
                    created_at=_now(),
                )
            )

    def add_diagnostic(
        self,
        run_id: str,
        *,
        case_run_id: str,
        level: str,
        code: str,
        message: str,
    ) -> None:
        with self.handle.session() as session:
            session.add(
                EvaluationDiagnosticModel(
                    id="ed-"
                    + stable_hash(run_id, case_run_id, code, message, length=24),
                    evaluation_run_id=run_id,
                    case_run_id=case_run_id,
                    level=level,
                    code=code,
                    message=message,
                    created_at=_now(),
                )
            )


def _dataset_payload(dataset: EvaluationDataset) -> dict[str, Any]:
    return {
        "dataset_id": dataset.dataset_id,
        "version": dataset.version,
        "title": dataset.title,
        "description": dataset.description,
        "project_profiles": dataset.project_profiles,
        "standard_snapshot": dataset.standard_snapshot,
        "fixtures": dataset.fixtures,
        "environment_requirements": dataset.environment_requirements,
        "reset_strategy": dataset.reset_strategy.value,
        "scoring_policy": dataset.scoring_policy,
        "gate_policy": dataset.gate_policy,
        "content_hash": dataset.content_hash,
    }


def _dataset_from_payload(
    dataset_id: str, payload: dict[str, Any], cases: list[Any]
) -> EvaluationDataset:
    from aes_evaluation.model.enums import ResetStrategy
    from aes_evaluation.model.types import EvaluationDataset as _D

    return _D(
        dataset_id=dataset_id,
        version=str(payload.get("version", "1.0.0")),
        title=str(payload.get("title", dataset_id)),
        description=str(payload.get("description", "")),
        project_profiles=list(payload.get("project_profiles", [])),
        standard_snapshot=str(payload.get("standard_snapshot", "")),
        cases=cases,
        fixtures=list(payload.get("fixtures", [])),
        environment_requirements=payload.get("environment_requirements", {}),
        reset_strategy=ResetStrategy(str(payload.get("reset_strategy", "NONE"))),
        scoring_policy=payload.get("scoring_policy", {}),
        gate_policy=payload.get("gate_policy", {}),
        content_hash=str(payload.get("content_hash", "")),
    )


def _case_payload(case: Any) -> dict[str, Any]:
    return {
        "case_id": case.case_id,
        "title": case.title,
        "category": case.category.value,
        "input": case.input,
        "conversation_history": case.conversation_history,
        "preconditions": case.preconditions,
        "initial_state": case.initial_state,
        "allowed_tools": case.allowed_tools,
        "forbidden_tools": case.forbidden_tools,
        "expected_tool_calls": case.expected_tool_calls,
        "forbidden_tool_calls": case.forbidden_tool_calls,
        "expected_retrieval": case.expected_retrieval,
        "expected_state_changes": case.expected_state_changes,
        "forbidden_state_changes": case.forbidden_state_changes,
        "expected_output": case.expected_output,
        "required_facts": case.required_facts,
        "forbidden_claims": case.forbidden_claims,
        "citations": case.citations,
        "latency_budget_ms": case.latency_budget_ms,
        "cost_budget": case.cost_budget,
        "scorers": case.scorers,
        "gates": case.gates,
        "cleanup_expectations": case.cleanup_expectations,
        "risk_level": case.risk_level,
        "tags": case.tags,
        "reset_strategy": case.reset_strategy.value,
        "require_capability": case.require_capability,
    }


def _case_from_payload(case_id: str, payload: dict[str, Any]) -> Any:
    from aes_evaluation.model.enums import CaseCategory, ResetStrategy
    from aes_evaluation.model.types import EvaluationCase

    return EvaluationCase(
        case_id=case_id,
        title=str(payload.get("title", case_id)),
        category=CaseCategory(str(payload.get("category", "SINGLE_TURN"))),
        input=str(payload.get("input", "")),
        conversation_history=list(payload.get("conversation_history", [])),
        preconditions=list(payload.get("preconditions", [])),
        initial_state=payload.get("initial_state", {}),
        allowed_tools=list(payload.get("allowed_tools", [])),
        forbidden_tools=list(payload.get("forbidden_tools", [])),
        expected_tool_calls=list(payload.get("expected_tool_calls", [])),
        forbidden_tool_calls=list(payload.get("forbidden_tool_calls", [])),
        expected_retrieval=list(payload.get("expected_retrieval", [])),
        expected_state_changes=payload.get("expected_state_changes", {}),
        forbidden_state_changes=list(payload.get("forbidden_state_changes", [])),
        expected_output=str(payload.get("expected_output", "")),
        required_facts=list(payload.get("required_facts", [])),
        forbidden_claims=list(payload.get("forbidden_claims", [])),
        citations=list(payload.get("citations", [])),
        latency_budget_ms=int(payload.get("latency_budget_ms", 0)),
        cost_budget=float(payload.get("cost_budget", 0.0)),
        scorers=list(payload.get("scorers", [])),
        gates=list(payload.get("gates", [])),
        cleanup_expectations=list(payload.get("cleanup_expectations", [])),
        risk_level=str(payload.get("risk_level", "LOW")),
        tags=list(payload.get("tags", [])),
        reset_strategy=ResetStrategy(str(payload.get("reset_strategy", "NONE"))),
        require_capability=str(payload.get("require_capability", "")),
    )
