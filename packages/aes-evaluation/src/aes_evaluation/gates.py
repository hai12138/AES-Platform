"""Runtime gate evaluation and case result classification."""

from __future__ import annotations

import json
import re
from typing import Any

from aes_evaluation.model.enums import CaseResultStatus, GateType
from aes_evaluation.model.types import GateResult, Score


class GateEvaluator:
    def evaluate(
        self,
        gates: list[dict[str, Any]],
        *,
        scores: list[Score],
        observations: dict[str, Any],
    ) -> list[GateResult]:
        results: list[GateResult] = []
        score_by_id = {score.scorer_id: score for score in scores}
        for gate in gates:
            gate_type = GateType(str(gate.get("type", "BOOLEAN")).upper())
            metric_id = str(gate.get("metric_id", ""))
            expected = gate.get("expected")
            operator = gate.get("operator", "==")
            blocking = bool(gate.get("blocking", True))
            actual: Any = None
            if metric_id.startswith("score:"):
                scorer = score_by_id.get(metric_id.split(":", 1)[1])
                actual = scorer.score if scorer else None
            elif metric_id == "exit_code":
                actual = observations.get("exit_code")
            elif metric_id == "case_timeout":
                actual = observations.get("timed_out", False)
            elif metric_id == "forbidden_tool":
                actual = observations.get("forbidden_tool_used", False)
            elif metric_id == "semantic":
                actual = observations.get("semantic_review")
            else:
                if metric_id in observations:
                    actual = observations.get(metric_id)
                elif metric_id == "stream_chunks":
                    actual = bool(observations.get("stream_chunks"))
                for metric in observations.get("metrics", []):
                    if metric.metric_id == metric_id or metric.name == metric_id:
                        actual = metric.value
                        break
            passed, reason = _evaluate(gate_type, actual, expected, operator)
            results.append(
                GateResult(
                    gate_id=str(gate.get("gate_id", metric_id)),
                    gate_type=gate_type,
                    metric_id=metric_id,
                    passed=passed,
                    blocking=blocking,
                    reason=reason,
                )
            )
        return results


def _evaluate(gate_type: GateType, actual: Any, expected: Any, operator: str) -> tuple[bool, str]:
    if gate_type == GateType.BOOLEAN:
        return bool(actual) == bool(expected), f"boolean {actual} vs {expected}"
    if gate_type == GateType.EXACT:
        return str(actual) == str(expected), f"exact {actual} vs {expected}"
    if gate_type == GateType.SET:
        expected_set = set(expected or [])
        actual_set = set(actual or [])
        return actual_set == expected_set, f"set {actual_set} vs {expected_set}"
    if gate_type == GateType.THRESHOLD or gate_type == GateType.RANGE:
        if actual is None:
            return False, f"metric {expected} unavailable"
        try:
            value = float(actual)
            target = float(expected)
        except (TypeError, ValueError):
            return False, f"non-numeric gate values {actual} {expected}"
        if operator in (">=", "ge"):
            return value >= target, f"{value} >= {target}"
        if operator in ("<=", "le"):
            return value <= target, f"{value} <= {target}"
        if operator in (">", "gt"):
            return value > target, f"{value} > {target}"
        if operator in ("<", "lt"):
            return value < target, f"{value} < {target}"
        if operator in ("==", "eq"):
            return value == target, f"{value} == {target}"
    if gate_type == GateType.MANUAL:
        return False, "manual gate requires explicit completion"
    if gate_type == GateType.SEMANTIC_REVIEW:
        return bool(actual and actual.get("status") == "COMPLETED" and actual.get("score", 0) >= 0.5), (
            "semantic gate not completed or below threshold"
        )
    if gate_type == GateType.COMPOSITE:
        return bool(actual), f"composite {actual}"
    return False, f"unsupported gate type {gate_type.value}"


def classify_case(
    *,
    exit_code: int | None,
    timed_out: bool,
    cancelled: bool,
    environment_blocked: bool,
    environment_contaminated: bool,
    not_applicable: bool,
    executed: bool,
    gate_results: list[GateResult],
    scores: list[Score],
    trace_completeness: float,
) -> CaseResultStatus:
    if not_applicable:
        return CaseResultStatus.NOT_APPLICABLE
    if not executed:
        return CaseResultStatus.NOT_EXECUTED
    if environment_blocked:
        return CaseResultStatus.ENVIRONMENT_BLOCKED
    if environment_contaminated:
        return CaseResultStatus.ENVIRONMENT_CONTAMINATED
    if cancelled:
        return CaseResultStatus.CANCELLED
    if timed_out:
        return CaseResultStatus.TIMED_OUT
    blocking_failures = [gate for gate in gate_results if not gate.passed and gate.blocking]
    if blocking_failures:
        return CaseResultStatus.FAILED
    scorer_errors = [score for score in scores if score.status.startswith("ERROR")]
    not_scored = [score for score in scores if score.status == "NOT_SCORED"]
    if scorer_errors or not_scored:
        return CaseResultStatus.INCONCLUSIVE
    if trace_completeness < 0.5:
        return CaseResultStatus.INCONCLUSIVE
    if not gate_results:
        return CaseResultStatus.INCONCLUSIVE
    passed = all(gate.passed for gate in gate_results)
    partial = any(not gate.passed for gate in gate_results if not gate.blocking)
    if passed:
        return CaseResultStatus.PASSED
    if partial:
        return CaseResultStatus.PARTIAL
    return CaseResultStatus.FAILED
