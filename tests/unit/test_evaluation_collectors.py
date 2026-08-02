"""S9 performance/cost collectors: explicit UNAVAILABLE semantics."""

from __future__ import annotations

from aes_evaluation.execution.collectors import CostCollector, PerformanceCollector


def test_unknown_metrics_are_unavailable_not_zero() -> None:
    samples = PerformanceCollector().collect(
        startup_ms=None, readiness_ms=None, ttfe_ms=None, ttfc_ms=None,
        total_latency_ms=100.0, tool_latency_ms=None, retrieval_latency_ms=None,
        model_latency_ms=None, peak_memory_mb=None, cpu_time_ms=None,
    )
    by_id = {sample.metric_id: sample for sample in samples}
    assert by_id["total_latency_ms"].available is True
    assert by_id["tool_latency_ms"].available is False
    assert by_id["tool_latency_ms"].value == 0.0  # 0.0 placeholder but flagged unavailable
    assert by_id["tool_latency_ms"].available is False


def test_cost_unknown_pricing_not_guessed() -> None:
    result = CostCollector().estimate(
        provider="mystery", model="unknown", tokens_in=10, tokens_out=10, cached_tokens=0
    )
    assert result["estimated_cost"] is None
    assert result["status"] == "UNAVAILABLE"
    assert "not guessed" in result["reason"]


def test_cost_missing_usage_not_guessed() -> None:
    result = CostCollector().estimate(
        provider="openai", model="gpt-4o-mini", tokens_in=None, tokens_out=None, cached_tokens=0
    )
    assert result["estimated_cost"] is None
    assert result["status"] == "UNAVAILABLE"


def test_cost_estimated_with_fixture_pricing() -> None:
    result = CostCollector().estimate(
        provider="openai", model="gpt-4o-mini",
        tokens_in=1000, tokens_out=500, cached_tokens=0,
    )
    assert result["status"] == "ESTIMATED"
    assert result["estimated_cost"] > 0
    assert result["pricing_model_id"] == "fixture-v1"
