"""Deterministic gate evaluation (S5)."""

from __future__ import annotations

from typing import Any, Callable

from aes_experiments.harness.base import RunOutcome
from aes_experiments.model import (
    ExperimentManifest,
    GateDefinition,
    GateResult,
    GateType,
    MetricResult,
)


def _numeric(value: Any) -> float | None:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


class DeterministicGateEvaluator:
    """Evaluates structured gates against collected metrics.

    Only deterministic operators are supported here; MANUAL_REVIEW gates never
    auto-pass and CUSTOM_DETERMINISTIC only runs registered built-in checks.
    """

    def __init__(self) -> None:
        self._custom_checks: dict[str, Callable[[dict[str, Any]], bool]] = {
            "exit_code_ok": lambda ctx: ctx.get("exit_code") == 0,
            "no_stderr": lambda ctx: not (ctx.get("stderr_text") or "").strip(),
        }

    def register_custom_check(self, check_id: str, fn: Callable[[dict[str, Any]], bool]) -> None:
        self._custom_checks[check_id] = fn

    def evaluate(
        self,
        manifest: ExperimentManifest,
        metrics: list[MetricResult],
        outcome: RunOutcome,
    ) -> list[GateResult]:
        metric_by_id = {metric.metric_id: metric for metric in metrics}
        results: list[GateResult] = []
        for gate in manifest.acceptance_gates:
            results.append(self._evaluate_gate(gate, metric_by_id, outcome))
        return results

    def _evaluate_gate(
        self,
        gate: GateDefinition,
        metric_by_id: dict[str, MetricResult],
        outcome: RunOutcome,
    ) -> GateResult:
        if gate.gate_type is GateType.MANUAL_REVIEW:
            return GateResult(
                gate_id=gate.gate_id,
                metric_id=gate.metric_id,
                operator="manual",
                expected="human review",
                actual="pending",
                passed=False,
                blocking=gate.blocking,
                reason="manual review gate is not completed",
            )
        metric = metric_by_id.get(gate.metric_id or "")
        actual: Any = metric.value if metric is not None else None
        if gate.gate_type is GateType.CUSTOM_DETERMINISTIC:
            check = self._custom_checks.get(gate.custom_check_id or gate.check)
            if check is None:
                return GateResult(
                    gate_id=gate.gate_id,
                    metric_id=gate.metric_id,
                    operator="custom",
                    expected=gate.custom_check_id or gate.check,
                    actual=actual,
                    passed=False,
                    blocking=gate.blocking,
                    reason=f"unknown deterministic check {gate.custom_check_id or gate.check}",
                )
            context = {
                "metrics": {metric.metric_id: metric.value for metric in metric_by_id.values()},
                "exit_code": outcome.exit_code,
                "stderr_text": _read_tail(outcome.stderr_path, 4096) if outcome.stderr_path else "",
                "stdout_text": _read_tail(outcome.stdout_path, 4096) if outcome.stdout_path else "",
            }
            try:
                passed = bool(check(context))
            except Exception:  # noqa: BLE001 - deterministic checks must not crash gates
                passed = False
            return GateResult(
                gate_id=gate.gate_id,
                metric_id=gate.metric_id,
                operator="custom",
                expected=gate.custom_check_id or gate.check,
                actual=passed,
                passed=passed,
                blocking=gate.blocking,
                reason="" if passed else "custom deterministic check failed",
            )
        if metric is None or metric.validity != "valid":
            return GateResult(
                gate_id=gate.gate_id,
                metric_id=gate.metric_id,
                operator=gate.operator or gate.gate_type.value,
                expected=gate.expected,
                actual=actual,
                passed=False,
                blocking=gate.blocking,
                reason=f"metric {gate.metric_id or '(none)'} is missing or invalid",
            )
        return self._apply_operator(gate, actual)

    def _apply_operator(self, gate: GateDefinition, actual: Any) -> GateResult:
        passed = False
        reason = ""
        if gate.gate_type is GateType.THRESHOLD:
            expected = gate.expected if gate.expected is not None else gate.min_value
            operator = gate.operator or ">="
            num_actual = _numeric(actual)
            num_expected = _numeric(expected)
            if num_actual is None or num_expected is None:
                reason = "threshold gate requires numeric metric"
            elif operator == ">=":
                passed = num_actual >= num_expected
            elif operator == "<=":
                passed = num_actual <= num_expected
            elif operator == ">":
                passed = num_actual > num_expected
            elif operator == "<":
                passed = num_actual < num_expected
            elif operator == "==":
                passed = num_actual == num_expected
            else:
                reason = f"unsupported operator {operator}"
            if not reason:
                reason = "" if passed else f"actual {actual} does not satisfy {operator} {expected}"
            return GateResult(
                gate_id=gate.gate_id,
                metric_id=gate.metric_id,
                operator=operator,
                expected=expected,
                actual=actual,
                passed=passed,
                blocking=gate.blocking,
                reason=reason,
            )
        if gate.gate_type is GateType.RANGE:
            num_actual = _numeric(actual)
            passed = (
                num_actual is not None
                and (gate.min_value is None or num_actual >= gate.min_value)
                and (gate.max_value is None or num_actual <= gate.max_value)
            )
            reason = "" if passed else f"actual {actual} outside range {gate.min_value}..{gate.max_value}"
            return GateResult(
                gate_id=gate.gate_id,
                metric_id=gate.metric_id,
                operator="range",
                expected=[gate.min_value, gate.max_value],
                actual=actual,
                passed=passed,
                blocking=gate.blocking,
                reason=reason,
            )
        if gate.gate_type is GateType.BOOLEAN:
            expected = True if gate.expected is None else bool(gate.expected)
            passed = bool(actual) is expected
            return GateResult(
                gate_id=gate.gate_id,
                metric_id=gate.metric_id,
                operator="bool",
                expected=expected,
                actual=bool(actual),
                passed=passed,
                blocking=gate.blocking,
                reason="" if passed else f"expected {expected}, got {actual}",
            )
        if gate.gate_type is GateType.EXACT_MATCH:
            passed = str(actual) == str(gate.expected)
            return GateResult(
                gate_id=gate.gate_id,
                metric_id=gate.metric_id,
                operator="==",
                expected=gate.expected,
                actual=actual,
                passed=passed,
                blocking=gate.blocking,
                reason="" if passed else f"expected {gate.expected!r}, got {actual!r}",
            )
        if gate.gate_type is GateType.SET_MEMBERSHIP:
            allowed = [str(value) for value in gate.allowed_values]
            passed = str(actual) in allowed
            return GateResult(
                gate_id=gate.gate_id,
                metric_id=gate.metric_id,
                operator="in",
                expected=allowed,
                actual=actual,
                passed=passed,
                blocking=gate.blocking,
                reason="" if passed else f"{actual!r} not in {allowed}",
            )
        return GateResult(
            gate_id=gate.gate_id,
            metric_id=gate.metric_id,
            operator=gate.gate_type.value,
            expected=gate.expected,
            actual=actual,
            passed=False,
            blocking=gate.blocking,
            reason=f"unsupported gate type {gate.gate_type.value}",
        )


def _read_tail(path: str, max_bytes: int) -> str:
    try:
        with open(path, "rb") as handle:
            handle.seek(0, 2)
            size = handle.tell()
            handle.seek(max(0, size - max_bytes))
            return handle.read().decode("utf-8", errors="replace")
    except OSError:
        return ""
