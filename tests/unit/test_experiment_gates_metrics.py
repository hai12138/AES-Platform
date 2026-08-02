"""Unit tests: deterministic gate evaluation and metric collection."""

from __future__ import annotations

from pathlib import Path

from aes_experiments.harness.base import RunOutcome, Workspace
from aes_experiments.harness.gates import DeterministicGateEvaluator
from aes_experiments.harness.metrics import JsonMetricCollector
from aes_experiments.model import (
    ExperimentManifest,
    GateDefinition,
    GateType,
    MetricResult,
)


def _manifest(gates: list[GateDefinition]) -> ExperimentManifest:
    return ExperimentManifest(
        experiment_id="EXP-aab-4-1",
        version=1,
        title="t",
        description="",
        chapter="c",
        source_snapshot_id="s",
        source_path="p",
        acceptance_gates=gates,
    )


def test_threshold_gate_passes_and_fails() -> None:
    evaluator = DeterministicGateEvaluator()
    gate = GateDefinition(
        gate_id="g1",
        description="recovery",
        gate_type=GateType.THRESHOLD,
        metric_id="recovery_rate",
        expected=0.8,
        operator=">=",
    )
    outcome = RunOutcome(exit_code=0, completed=True, timed_out=False, interrupted=False)
    passed = evaluator.evaluate(
        _manifest([gate]),
        [MetricResult(metric_id="recovery_rate", name="recovery", value=0.9)],
        outcome,
    )[0]
    assert passed.passed is True
    failed = evaluator.evaluate(
        _manifest([gate]),
        [MetricResult(metric_id="recovery_rate", name="recovery", value=0.5)],
        outcome,
    )[0]
    assert failed.passed is False
    assert failed.blocking is True


def test_missing_metric_never_passes() -> None:
    evaluator = DeterministicGateEvaluator()
    gate = GateDefinition(
        gate_id="g1",
        description="recovery",
        gate_type=GateType.THRESHOLD,
        metric_id="recovery_rate",
        expected=0.8,
        operator=">=",
    )
    outcome = RunOutcome(exit_code=0, completed=True, timed_out=False, interrupted=False)
    result = evaluator.evaluate(_manifest([gate]), [], outcome)[0]
    assert result.passed is False
    assert "missing" in result.reason


def test_manual_review_never_auto_passes() -> None:
    evaluator = DeterministicGateEvaluator()
    gate = GateDefinition(
        gate_id="g1",
        description="human",
        gate_type=GateType.MANUAL_REVIEW,
    )
    outcome = RunOutcome(exit_code=0, completed=True, timed_out=False, interrupted=False)
    result = evaluator.evaluate(_manifest([gate]), [], outcome)[0]
    assert result.passed is False
    assert "manual" in result.reason


def test_range_and_set_membership() -> None:
    evaluator = DeterministicGateEvaluator()
    range_gate = GateDefinition(
        gate_id="r",
        description="range",
        gate_type=GateType.RANGE,
        metric_id="latency",
        min_value=0.0,
        max_value=5.0,
    )
    set_gate = GateDefinition(
        gate_id="s",
        description="set",
        gate_type=GateType.SET_MEMBERSHIP,
        metric_id="mode",
        allowed_values=["a", "b"],
    )
    outcome = RunOutcome(exit_code=0, completed=True, timed_out=False, interrupted=False)
    results = evaluator.evaluate(
        _manifest([range_gate, set_gate]),
        [
            MetricResult(metric_id="latency", name="latency", value=1.2),
            MetricResult(metric_id="mode", name="mode", value="a"),
        ],
        outcome,
    )
    assert results[0].passed is True
    assert results[1].passed is True


def test_exit_code_custom_check() -> None:
    evaluator = DeterministicGateEvaluator()
    gate = GateDefinition(
        gate_id="c",
        description="exit ok",
        gate_type=GateType.CUSTOM_DETERMINISTIC,
        custom_check_id="exit_code_ok",
    )
    ok = evaluator.evaluate(
        _manifest([gate]), [], RunOutcome(exit_code=0, completed=True, timed_out=False, interrupted=False)
    )[0]
    bad = evaluator.evaluate(
        _manifest([gate]), [], RunOutcome(exit_code=1, completed=False, timed_out=False, interrupted=False)
    )[0]
    assert ok.passed is True
    assert bad.passed is False


def test_metric_collector_reads_metrics_file(tmp_path: Path) -> None:
    collector = JsonMetricCollector()
    workspace = Workspace(
        workspace_id="ws-1", root=tmp_path, artifacts_dir=tmp_path / "artifacts"
    )
    (tmp_path / "artifacts").mkdir()
    (tmp_path / "metrics.json").write_text(
        '{"recovery_rate": {"value": 0.92, "unit": "ratio"}, "ok": true}',
        encoding="utf-8",
    )
    outcome = RunOutcome(exit_code=0, completed=True, timed_out=False, interrupted=False)
    metrics = collector.collect(_manifest([]), workspace, outcome)
    by_id = {metric.metric_id: metric for metric in metrics}
    assert by_id["exit_code"].value == 0
    assert by_id["recovery_rate"].value == 0.92
    assert by_id["ok"].value is True


def test_missing_required_metrics_detected() -> None:
    collector = JsonMetricCollector()
    gate = GateDefinition(
        gate_id="g",
        description="d",
        gate_type=GateType.THRESHOLD,
        metric_id="core_metric",
        expected=1,
        operator=">=",
    )
    missing = collector.missing_required_metrics(_manifest([gate]), [])
    assert missing == ["core_metric"]
