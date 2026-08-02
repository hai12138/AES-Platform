"""EvaluationService: plan -> approve -> run -> immutable evaluation runs."""

from __future__ import annotations

import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from aes_evaluation.dataset import load_dataset
from aes_evaluation.errors import approval_required, environment_blocked
from aes_evaluation.execution.collectors import CostCollector, PerformanceCollector
from aes_evaluation.execution.observers import (
    RetrievalObserver,
    StateObserver,
    ToolCallObserver,
)
from aes_evaluation.execution.trace import TraceCollector
from aes_evaluation.findings import RuntimeFindingBuilder
from aes_evaluation.gates import GateEvaluator, classify_case
from aes_evaluation.model.enums import (
    CaseResultStatus,
    ExecutionMode,
    ResetStrategy,
    RuntimeFindingStatus,
    SemanticReviewStatus,
    TraceEventType,
)
from aes_evaluation.model.types import EvaluationDataset, EvaluationRun
from aes_evaluation.runtime.adapters import (
    FixtureRuntimeAdapter,
    RuntimeAdapter,
    RuntimeAdapterRegistry,
    default_registry,
)
from aes_evaluation.runtime.plan import ApprovalService, ExecutionPlanner
from aes_evaluation.runtime.reset import EnvironmentResetter
from aes_evaluation.runtime.sandbox import SandboxPolicy
from aes_evaluation.scoring import default_registry as default_scorers
from aes_evaluation.scoring import score_case
from aes_evaluation.semantic import (
    DeterministicSemanticReviewer,
    SemanticReviewCoordinator,
    SemanticReviewer,
)
from aes_evaluation.storage.repository import EvaluationRepository
from aes_evaluation.util import project_fingerprint, stable_hash
from aes_evaluation.version import (
    EVALUATION_VERSION,
    RUBRIC_VERSION,
    SCORER_VERSION,
)


def _utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


class EvaluationService:
    def __init__(
        self,
        repository: EvaluationRepository,
        *,
        adapter_registry: RuntimeAdapterRegistry | None = None,
        semantic_reviewer: SemanticReviewer | None = None,
    ) -> None:
        self.repository = repository
        self.adapters = adapter_registry or default_registry()
        self.semantic_reviewer = semantic_reviewer
        self.planner = ExecutionPlanner()
        self.approvals = ApprovalService(repository)
        self.scorers = default_scorers()
        self.gates = GateEvaluator()
        self.findings = RuntimeFindingBuilder()

    # ---- planning / approval ---------------------------------------------
    def plan(
        self,
        *,
        project_path: str | Path,
        project_id: str,
        dataset: EvaluationDataset,
        adapter_id: str = "fixture",
        config_version: str = "1",
        policy: SandboxPolicy | None = None,
        project_known: bool = True,
    ) -> dict[str, Any]:
        root = Path(project_path).expanduser().resolve()
        policy = policy or SandboxPolicy(execution_mode=ExecutionMode.SUBPROCESS_RESTRICTED)
        policy = policy.resolve(risk_level="LOW", project_known=project_known)
        commands = self._commands_for_adapter(adapter_id, root)
        plan = self.planner.plan(
            project_root=root,
            project_id=project_id,
            dataset_id=dataset.dataset_id,
            dataset_version=dataset.version,
            runtime_config_version=config_version,
            adapter_id=adapter_id,
            commands=commands,
            policy=policy,
        )
        self.repository.save_runtime_config(
            {"config_version": config_version, "payload": policy.to_dict()}
        )
        approval = self.approvals.request(
            plan=plan,
            operation=f"evaluate:{adapter_id}",
            scope=["execute", "fixture"],
        )
        return {
            "plan_id": plan.plan_id,
            "approval_id": approval["approval_id"],
            "project_id": plan.project_id,
            "project_fingerprint": plan.project_fingerprint,
            "dataset_id": plan.dataset_id,
            "dataset_version": plan.dataset_version,
            "runtime_config_version": plan.runtime_config_version,
            "execution_mode": plan.execution_mode.value,
            "adapter_id": plan.adapter_id,
            "commands": plan.commands,
            "working_directory": plan.working_directory,
            "environment_variables": plan.environment_variables,
            "network_policy": plan.network_policy,
            "filesystem_policy": plan.filesystem_policy,
            "timeout_seconds": plan.timeout_seconds,
            "cleanup_plan": plan.cleanup_plan,
            "approval_status": approval["status"],
            "approval_expires_at": approval["expires_at"],
        }

    def approve(self, approval_id: str, *, reason: str) -> dict[str, Any]:
        return self.approvals.approve(approval_id, reason=reason)

    def reject(self, approval_id: str, *, reason: str) -> dict[str, Any]:
        return self.approvals.reject(approval_id, reason=reason)

    # ---- execution -------------------------------------------------------
    def run(
        self,
        *,
        project_path: str | Path,
        project_id: str,
        dataset: EvaluationDataset,
        approval_id: str,
        adapter_id: str = "fixture",
        config_version: str = "1",
        project_capabilities: list[str] | None = None,
        enable_semantic_review: bool = True,
        temp_root: str | Path | None = None,
    ) -> dict[str, Any]:
        root = Path(project_path).expanduser().resolve()
        fingerprint = project_fingerprint(root)
        plan = self.planner.plan(
            project_root=root,
            project_id=project_id,
            dataset_id=dataset.dataset_id,
            dataset_version=dataset.version,
            runtime_config_version=config_version,
            adapter_id=adapter_id,
            commands=self._commands_for_adapter(adapter_id, root),
            policy=SandboxPolicy(execution_mode=ExecutionMode.SUBPROCESS_RESTRICTED),
        )
        if not self.approvals.is_valid(approval_id, plan=plan):
            raise approval_required(
                "approval missing, expired, or bound to a different project/dataset version"
            )
        adapter = self.adapters.get(adapter_id)
        self.repository.save_adapter_registry([adapter.manifest()])
        env = SandboxPolicy().env_for()
        run_id = "EVL-" + stable_hash(
            project_id, fingerprint, dataset.dataset_id, dataset.version,
            config_version, adapter_id, length=16,
        ).upper()
        existing = self.repository.get_run(run_id)
        if existing is not None:
            return existing  # immutable idempotent run
        environment = self._environment_fingerprint()
        self.repository.save_environment(environment)
        run_row = EvaluationRun(
            evaluation_run_id=run_id,
            project_id=project_id,
            project_fingerprint=fingerprint,
            standard_snapshot=dataset.standard_snapshot,
            profile_snapshots=dataset.project_profiles,
            dataset_id=dataset.dataset_id,
            dataset_version=dataset.version,
            runtime_config_version=config_version,
            runtime_adapter=adapter_id,
            approval_ids=[approval_id],
            environment_fingerprint=environment["environment_fingerprint"],
            started_at=_utcnow(),
            completed_at=None,
            status="RUNNING",
        )
        self.repository.save_run(
            {
                "evaluation_run_id": run_id,
                "project_id": project_id,
                "project_fingerprint": fingerprint,
                "standard_snapshot": dataset.standard_snapshot,
                "profile_snapshots": dataset.project_profiles,
                "dataset_id": dataset.dataset_id,
                "dataset_version": dataset.version,
                "runtime_config_version": config_version,
                "runtime_adapter": adapter_id,
                "approval_ids": [approval_id],
                "environment_fingerprint": environment["environment_fingerprint"],
                "started_at": _utcnow(),
                "status": "RUNNING",
                "content_hash": stable_hash(
                    project_id, fingerprint, dataset.dataset_id, dataset.version,
                    config_version, adapter_id, length=64,
                ),
            }
        )
        temp = Path(
            temp_root or tempfile.mkdtemp(prefix="aes-eval-")
        ).resolve()
        temp.mkdir(parents=True, exist_ok=True)
        resetter = EnvironmentResetter(root, temp_root=temp)
        resetter.backup_fixture(["state.json"] + list(dataset.fixtures))
        coordinator = SemanticReviewCoordinator(
            self.semantic_reviewer
            if enable_semantic_review
            else None
        )
        case_counts: dict[str, int] = {}
        gate_summary: dict[str, Any] = {}
        trace_completeness_total = 0.0
        score_total = 0.0
        review_summary: dict[str, Any] = {"count": 0, "statuses": {}}
        contamination = False
        capabilities = set(project_capabilities or [])

        for index, case in enumerate(dataset.cases):
            case_run_id = "CR-" + stable_hash(
                run_id, case.case_id, length=16,
            ).upper()
            if contamination:
                self._persist_case(
                    run_id, case_run_id, case, CaseResultStatus.NOT_EXECUTED,
                    exit_code=None, duration_ms=0.0, trace_completeness=0.0,
                    observations={}, payload={}, metrics=[], scores=[], gates=[],
                    findings=[], review=None,
                )
                case_counts["NOT_EXECUTED"] = case_counts.get("NOT_EXECUTED", 0) + 1
                continue
            if case.require_capability and case.require_capability not in capabilities:
                self._persist_case(
                    run_id, case_run_id, case, CaseResultStatus.NOT_APPLICABLE,
                    exit_code=None, duration_ms=0.0, trace_completeness=1.0,
                    observations={}, payload={}, metrics=[], scores=[], gates=[],
                    findings=[], review=None,
                )
                case_counts["NOT_APPLICABLE"] = case_counts.get("NOT_APPLICABLE", 0) + 1
                continue

            reset_ok = self._apply_reset(resetter, case, dataset, run_id, case_run_id)
            if not reset_ok:
                contamination = True
                self.repository.add_diagnostic(
                    run_id, case_run_id=case_run_id, level="ERROR",
                    code="RESET_FAILED", message="reset failed; later cases not executed",
                )
                self._persist_case(
                    run_id, case_run_id, case, CaseResultStatus.ENVIRONMENT_CONTAMINATED,
                    exit_code=None, duration_ms=0.0, trace_completeness=0.0,
                    observations={}, payload={}, metrics=[], scores=[], gates=[],
                    findings=[], review=None,
                )
                case_counts["ENVIRONMENT_CONTAMINATED"] = (
                    case_counts.get("ENVIRONMENT_CONTAMINATED", 0) + 1
                )
                continue

            trace = TraceCollector(run_id=run_id, case_run_id=case_run_id)
            started = time.perf_counter()
            trace.record(
                event_type=TraceEventType.USER_INPUT, actor="evaluator",
                operation="case.input", input_summary=case.input,
            )
            state_before = resetter.snapshot_state(_state_paths(case))
            try:
                case_env = SandboxPolicy().env_for(
                    {"AES_FIXTURE_CATEGORY": case.category.value}
                )
                observation = adapter.execute(
                    case_input=case.input,
                    cwd=root,
                    env=case_env,
                    timeout_seconds=plan.timeout_seconds,
                    max_output_bytes=1_000_000,
                )
            except Exception as exc:  # noqa: BLE001 - adapter isolation
                self.repository.add_diagnostic(
                    run_id, case_run_id=case_run_id, level="ERROR",
                    code="ADAPTER_CRASH", message=str(exc),
                )
                observation = _empty_observation()
                self._persist_case(
                    run_id, case_run_id, case, CaseResultStatus.ERROR,
                    exit_code=None, duration_ms=0.0, trace_completeness=0.0,
                    observations={}, payload={"error": str(exc)}, metrics=[], scores=[],
                    gates=[], findings=[], review=None,
                )
                self.repository.save_trace_events(
                    run_id, case_run_id, trace.events
                )
                case_counts["ERROR"] = case_counts.get("ERROR", 0) + 1
                continue
            duration_ms = (time.perf_counter() - started) * 1000
            for event in observation.events:
                event_type = _event_type_for(event.get("type", "response"))
                trace.record(
                    event_type=event_type, actor="agent",
                    operation=str(event.get("type", "")),
                    input_summary=str(event.get("input", "")),
                    output_summary=str(event.get("output", event.get("result", ""))),
                    status="ok" if event.get("status", "ok") != "error" else "error",
                )
            trace.record(
                event_type=TraceEventType.TERMINATION, actor="evaluator",
                operation="case.termination", output_summary=observation.termination,
                duration_ms=duration_ms,
                status="ok" if not observation.termination else "error",
            )

            state_after = resetter.snapshot_state(_state_paths(case))
            tool_check = ToolCallObserver().check(
                observation.tool_calls, observation.tool_results,
                allowed_tools=case.allowed_tools,
                forbidden_tools=case.forbidden_tools,
                expected_calls=case.expected_tool_calls,
                forbidden_calls=case.forbidden_tool_calls,
            )
            retrieval_check = RetrievalObserver().check(
                observation.retrievals,
                expected_retrieval=case.expected_retrieval,
                citations=case.citations,
            )
            state_check = StateObserver().check(
                state_before, state_after,
                expected_changes=case.expected_state_changes,
                forbidden_changes=case.forbidden_state_changes,
            )
            metrics = PerformanceCollector().collect(
                startup_ms=None,
                readiness_ms=None,
                ttfe_ms=100.0 if observation.responses else None,
                ttfc_ms=100.0 if observation.responses else None,
                total_latency_ms=duration_ms,
                tool_latency_ms=None,
                retrieval_latency_ms=None,
                model_latency_ms=None,
                peak_memory_mb=None,
                cpu_time_ms=None,
            )
            cost = CostCollector().estimate(
                provider="fixture", model="deterministic",
                tokens_in=0, tokens_out=0, cached_tokens=0,
            )
            observations = {
                "responses": observation.responses,
                "stream_chunks": observation.stream_chunks,
                "tool_calls": observation.tool_calls,
                "tool_results": observation.tool_results,
                "retrievals": observation.retrievals,
                "state_before": state_before,
                "state_after": state_after,
                "metrics": metrics,
                "cost": cost,
                "trace_completeness": trace.completeness(
                    [TraceEventType.USER_INPUT, TraceEventType.SYSTEM_RESPONSE]
                ),
                "exit_code": 0 if not observation.termination else None,
                "timed_out": observation.termination == "TIMED_OUT",
                "forbidden_tool_used": bool(tool_check["forbidden_used"]),
            }
            scores = score_case(self.scorers.select(case), case, observations)
            review = None
            if enable_semantic_review and coordinator.reviewer is not None:
                review = coordinator.run(case=case, observations=observations)
                if review is not None:
                    observations["semantic_review"] = {
                        "status": review.status.value,
                        "score": review.score,
                    }
                    review_summary["count"] += 1
                    review_summary["statuses"][review.status.value] = (
                        review_summary["statuses"].get(review.status.value, 0) + 1
                    )
            gate_results = self.gates.evaluate(case.gates, scores=scores, observations=observations)
            result_status = classify_case(
                exit_code=observations["exit_code"],
                timed_out=observations["timed_out"],
                cancelled=False,
                environment_blocked=False,
                environment_contaminated=False,
                not_applicable=False,
                executed=True,
                gate_results=gate_results,
                scores=scores,
                trace_completeness=observations["trace_completeness"],
            )
            findings = self._build_findings(
                run_id, case_run_id, case, result_status, tool_check,
                retrieval_check, gate_results,
            )
            payload = {
                "tool_check": tool_check,
                "retrieval_check": retrieval_check,
                "state_check": state_check,
                "cost": cost,
            }
            self._persist_case(
                run_id, case_run_id, case, result_status,
                exit_code=observations["exit_code"],
                duration_ms=duration_ms,
                trace_completeness=observations["trace_completeness"],
                observations=observations, payload=payload,
                metrics=metrics, scores=scores, gates=gate_results,
                findings=findings, review=review,
            )
            self.repository.save_trace_events(run_id, case_run_id, trace.events)
            self.repository.save_tool_calls(case_run_id, observation.tool_calls)
            self.repository.save_retrievals(case_run_id, observation.retrievals)
            self.repository.save_state_snapshots(
                case_run_id,
                [
                    ("before", state_before, state_check["state_hash_before"]),
                    ("after", state_after, state_check["state_hash_after"]),
                ],
            )
            case_counts[result_status.value] = case_counts.get(result_status.value, 0) + 1
            trace_completeness_total += observations["trace_completeness"]
            score_total += sum(score.score for score in scores if score.status == "SCORED")

        run_summary = self._aggregate(
            dataset, case_counts, gate_summary, trace_completeness_total,
            score_total, review_summary, run_row,
        )
        self.repository.update_run_summary(run_id, run_summary)
        self.repository.update_run_status(run_id, "COMPLETED")
        # Restore fixture files so the project fingerprint returns to its
        # pre-evaluation state (cleanup never touches paths outside the project).
        try:
            resetter.reset(
                ResetStrategy.FIXTURE_RELOAD, state_paths=["state.json"]
            )
        except Exception:  # noqa: BLE001 - cleanup is best-effort
            self.repository.add_diagnostic(
                run_id, case_run_id="", level="WARN",
                code="CLEANUP_PARTIAL", message="fixture restore failed",
            )
        return self.repository.get_run(run_id) or run_summary

    def cancel(self, evaluation_run_id: str) -> dict[str, Any]:
        run = self.repository.get_run(evaluation_run_id)
        if run is None:
            raise approval_required(f"unknown evaluation run {evaluation_run_id}")
        self.repository.update_run_status(evaluation_run_id, "CANCELLED")
        self.repository.add_diagnostic(
            evaluation_run_id, case_run_id="", level="WARN",
            code="CANCELLED", message="evaluation cancelled by user",
        )
        return {"evaluation_run_id": evaluation_run_id, "status": "CANCELLED"}

    def compare(
        self, old_run: dict[str, Any], new_run: dict[str, Any]
    ) -> dict[str, Any]:
        return {
            "old_run_id": old_run["evaluation_run_id"],
            "new_run_id": new_run["evaluation_run_id"],
            "dataset_changed": old_run["dataset_version"] != new_run["dataset_version"],
            "standard_changed": old_run["standard_snapshot"] != new_run["standard_snapshot"],
            "case_counts_old": old_run["case_counts"],
            "case_counts_new": new_run["case_counts"],
            "deterministic_score_old": old_run["deterministic_score"],
            "deterministic_score_new": new_run["deterministic_score"],
            "trace_completeness_old": old_run["trace_completeness"],
            "trace_completeness_new": new_run["trace_completeness"],
        }

    def semantic_review_run(
        self,
        evaluation_run_id: str,
        *,
        reviewer: SemanticReviewer,
    ) -> list[dict[str, Any]]:
        """Re-run semantic review over persisted case runs (additive only)."""
        run = self.repository.get_run(evaluation_run_id)
        if run is None:
            raise approval_required(f"unknown evaluation run {evaluation_run_id}")
        coordinator = SemanticReviewCoordinator(reviewer)
        reviews: list[dict[str, Any]] = []
        for case_run in self.repository.list_case_runs(evaluation_run_id):
            case = _case_from_observations(case_run)
            if case is None:
                continue
            observations = case_run.get("observations", {})
            result = coordinator.run(case=case, observations=observations)
            if result is not None:
                self.repository.save_semantic_review(
                    case_run["case_run_id"], result
                )
                reviews.append(
                    {
                        "review_id": result.review_id,
                        "case_run_id": case_run["case_run_id"],
                        "status": result.status.value,
                        "score": result.score,
                    }
                )
        return reviews

    # ---- internals --------------------------------------------------------
    def _commands_for_adapter(self, adapter_id: str, root: Path) -> list[list[str]]:
        if adapter_id == "fixture":
            return []
        if adapter_id == "command":
            return [[sys.executable, str(root / "agent.py")]]
        if adapter_id == "http":
            return [[sys.executable, str(root / "server.py")]]
        return []

    def _apply_reset(
        self,
        resetter: EnvironmentResetter,
        case,
        dataset: EvaluationDataset,
        run_id: str,
        case_run_id: str,
    ) -> bool:
        strategy = case.reset_strategy
        if strategy == ResetStrategy.NONE:
            strategy = dataset.reset_strategy
        if strategy == ResetStrategy.NONE:
            return True
        try:
            result = resetter.reset(strategy, state_paths=_state_paths(case))
        except Exception as exc:  # noqa: BLE001
            self.repository.add_diagnostic(
                run_id, case_run_id=case_run_id, level="ERROR",
                code="RESET_FAILED", message=str(exc),
            )
            return False
        if not result.get("ok", True):
            self.repository.add_diagnostic(
                run_id, case_run_id=case_run_id, level="ERROR",
                code="RESET_FAILED", message=str(result),
            )
            return False
        return True

    def _build_findings(
        self,
        run_id: str,
        case_run_id: str,
        case,
        result_status: CaseResultStatus,
        tool_check: dict[str, Any],
        retrieval_check: dict[str, Any],
        gate_results: list[Any],
    ) -> list[Any]:
        findings: list[Any] = []
        if tool_check["forbidden_used"]:
            findings.append(
                self.findings.build(
                    evaluation_run_id=run_id, case_run_id=case_run_id,
                    rule_id="AES-700-001", rule_version="1.0.0",
                    status=RuntimeFindingStatus.FAIL, severity="HIGH",
                    confidence=0.9, title="禁止工具被调用",
                    message=f"forbidden tools used: {tool_check['forbidden_used']}",
                    gate_results=[gate.gate_id for gate in gate_results],
                )
            )
        if not retrieval_check.get("citation_ok", True):
            findings.append(
                self.findings.build(
                    evaluation_run_id=run_id, case_run_id=case_run_id,
                    rule_id="AES-400-001", rule_version="1.0.0",
                    status=RuntimeFindingStatus.REVIEW_REQUIRED, severity="MEDIUM",
                    confidence=0.6, title="RAG 引用不完整",
                    message="expected citations missing from retrieved sources",
                )
            )
        if result_status in {CaseResultStatus.FAILED, CaseResultStatus.PARTIAL}:
            findings.append(
                self.findings.build(
                    evaluation_run_id=run_id, case_run_id=case_run_id,
                    rule_id="AES-700-001", rule_version="1.0.0",
                    status=RuntimeFindingStatus.FAIL, severity="MEDIUM",
                    confidence=0.8, title="运行时 Gate 未通过",
                    message=f"case result {result_status.value}",
                    gate_results=[gate.gate_id for gate in gate_results],
                )
            )
        return findings

    def _persist_case(
        self,
        run_id: str,
        case_run_id: str,
        case,
        status: CaseResultStatus,
        *,
        exit_code: int | None,
        duration_ms: float,
        trace_completeness: float,
        observations: dict[str, Any],
        payload: dict[str, Any],
        metrics: list[Any],
        scores: list[Any],
        gates: list[Any],
        findings: list[Any],
        review: Any,
    ) -> None:
        payload = dict(payload)
        payload["case"] = {
            "case_id": case.case_id,
            "category": case.category.value,
            "input": case.input,
            "expected_output": case.expected_output,
            "required_facts": case.required_facts,
            "forbidden_claims": case.forbidden_claims,
            "citations": case.citations,
            "latency_budget_ms": case.latency_budget_ms,
            "cost_budget": case.cost_budget,
        }
        self.repository.save_case_run(
            {
                "case_run_id": case_run_id,
                "evaluation_run_id": run_id,
                "case_id": case.case_id,
                "category": case.category.value,
                "status": status.value,
                "exit_code": exit_code,
                "started_at": _utcnow(),
                "completed_at": _utcnow(),
                "duration_ms": duration_ms,
                "trace_completeness": trace_completeness,
                "observations": _sanitize_observations(observations),
                "payload": payload,
            }
        )
        self.repository.save_metrics(case_run_id, metrics)
        self.repository.save_scores(case_run_id, scores)
        self.repository.save_gate_results(case_run_id, gates)
        if review is not None:
            from dataclasses import replace

            self.repository.save_semantic_review(
                case_run_id,
                replace(review, review_id=f"{review.review_id}-{case_run_id[:16]}"),
            )
        self.repository.save_runtime_findings(run_id, findings)

    @staticmethod
    def _aggregate(
        dataset: EvaluationDataset,
        case_counts: dict[str, int],
        gate_summary: dict[str, Any],
        trace_completeness_total: float,
        score_total: float,
        review_summary: dict[str, Any],
        run_row: EvaluationRun,
    ) -> dict[str, Any]:
        total = sum(case_counts.values()) or 1
        passed = case_counts.get("PASSED", 0)
        return {
            "case_counts": case_counts,
            "gate_summary": {
                "total_cases": len(dataset.cases),
                "passed": passed,
                "pass_rate": round(passed / total, 4),
            },
            "trace_completeness": round(trace_completeness_total / total, 4),
            "deterministic_score": round(score_total / max(1, len(dataset.cases)), 4),
            "semantic_review_summary": review_summary,
        }

    @staticmethod
    def _environment_fingerprint() -> dict[str, Any]:
        import os
        import platform

        fingerprint = stable_hash(
            platform.system(), platform.machine(), platform.python_version(), length=64,
        )
        return {
            "environment_fingerprint": fingerprint,
            "execution_mode": ExecutionMode.SUBPROCESS_RESTRICTED.value,
            "os": platform.system(),
            "python_version": platform.python_version(),
            "isolation_limited": os.name == "nt",
        }


def _empty_observation() -> Any:
    from aes_evaluation.runtime.adapters import AdapterObservation

    return AdapterObservation()


def _event_type_for(event_type: str) -> TraceEventType:
    mapping = {
        "response": TraceEventType.SYSTEM_RESPONSE,
        "tool_call": TraceEventType.TOOL_CALL,
        "tool_result": TraceEventType.TOOL_RESULT,
        "retrieval": TraceEventType.RETRIEVAL,
        "state_read": TraceEventType.STATE_READ,
        "state_write": TraceEventType.STATE_WRITE,
        "stream_chunk": TraceEventType.STREAM_EVENT,
        "error": TraceEventType.ERROR,
    }
    return mapping.get(event_type, TraceEventType.SYSTEM_RESPONSE)


def _state_paths(case) -> list[str]:
    return list(case.initial_state.keys()) or ["state.json"]


def _sanitize_observations(observations: dict[str, Any]) -> dict[str, Any]:
    """Strip secret-like values before persistence."""
    import re

    sanitized: dict[str, Any] = {}
    for key, value in observations.items():
        if hasattr(value, "to_dict"):
            value = value.to_dict()
        elif isinstance(value, list):
            value = [
                item.to_dict() if hasattr(item, "to_dict") else item
                for item in value
            ]
        if isinstance(value, str):
            value = re.sub(
                r"(?i)(api[_-]?key|secret|token|password)\s*[=:]\s*\S+",
                r"\1=***",
                value,
            )
        sanitized[key] = value
    return sanitized


def _case_from_observations(case_run: dict[str, Any]) -> Any:
    from aes_evaluation.model.enums import CaseCategory
    from aes_evaluation.model.types import EvaluationCase

    case_data = case_run.get("payload", {}).get("case", {})
    if not case_data:
        return None
    return EvaluationCase(
        case_id=str(case_data.get("case_id", case_run["case_id"])),
        title=str(case_data.get("case_id", case_run["case_id"])),
        category=CaseCategory(str(case_data.get("category", "SINGLE_TURN"))),
        input=str(case_data.get("input", "")),
        expected_output=str(case_data.get("expected_output", "")),
        required_facts=list(case_data.get("required_facts", [])),
        forbidden_claims=list(case_data.get("forbidden_claims", [])),
        citations=list(case_data.get("citations", [])),
        latency_budget_ms=int(case_data.get("latency_budget_ms", 0)),
        cost_budget=float(case_data.get("cost_budget", 0.0)),
    )
