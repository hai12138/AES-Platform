"""S9 gate evaluation and case classification tests."""

from __future__ import annotations

from aes_evaluation.gates import GateEvaluator, classify_case
from aes_evaluation.model.enums import CaseResultStatus, GateType
from aes_evaluation.model.types import GateResult, Score


def test_threshold_gate() -> None:
    gates = [
        {"gate_id": "g1", "metric_id": "score:exact_match", "type": "THRESHOLD",
         "operator": ">=", "expected": 1, "blocking": True}
    ]
    scores = [Score("exact_match", "1", 1.0, True, "ok")]
    results = GateEvaluator().evaluate(gates, scores=scores, observations={})
    assert results[0].passed is True
    assert results[0].gate_type == GateType.THRESHOLD


def test_boolean_gate_on_observation() -> None:
    gates = [
        {"gate_id": "g2", "metric_id": "stream_chunks", "type": "BOOLEAN",
         "expected": True, "blocking": True}
    ]
    results = GateEvaluator().evaluate(
        gates, scores=[], observations={"stream_chunks": ["a"]}
    )
    assert results[0].passed is True
    results = GateEvaluator().evaluate(
        gates, scores=[], observations={"stream_chunks": []}
    )
    assert results[0].passed is False


def test_exit_code_zero_does_not_mean_pass() -> None:
    gates = [
        {"gate_id": "g3", "metric_id": "score:exact_match", "type": "THRESHOLD",
         "operator": ">=", "expected": 1, "blocking": True}
    ]
    results = GateEvaluator().evaluate(
        gates, scores=[Score("exact_match", "1", 0.0, False, "mismatch")],
        observations={"exit_code": 0},
    )
    status = classify_case(
        exit_code=0, timed_out=False, cancelled=False,
        environment_blocked=False, environment_contaminated=False,
        not_applicable=False, executed=True,
        gate_results=results, scores=[Score("exact_match", "1", 0.0, False, "m")],
        trace_completeness=1.0,
    )
    assert status == CaseResultStatus.FAILED


def test_manual_gate_not_completed_fails() -> None:
    gates = [{"gate_id": "m1", "metric_id": "manual", "type": "MANUAL", "blocking": True}]
    results = GateEvaluator().evaluate(gates, scores=[], observations={})
    assert results[0].passed is False
    assert "manual" in results[0].reason


def test_not_applicable_not_in_denominator() -> None:
    status = classify_case(
        exit_code=None, timed_out=False, cancelled=False,
        environment_blocked=False, environment_contaminated=False,
        not_applicable=True, executed=False,
        gate_results=[], scores=[], trace_completeness=0.0,
    )
    assert status == CaseResultStatus.NOT_APPLICABLE
