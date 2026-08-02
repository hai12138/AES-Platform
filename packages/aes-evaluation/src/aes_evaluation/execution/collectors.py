"""Performance and cost collectors with explicit UNAVAILABLE semantics."""

from __future__ import annotations

from typing import Any

from aes_evaluation.model.types import MetricSample
from aes_evaluation.version import PRICING_VERSION


UNAVAILABLE = "UNAVAILABLE"


class PerformanceCollector:
    def collect(
        self,
        *,
        startup_ms: float | None,
        readiness_ms: float | None,
        ttfe_ms: float | None,
        ttfc_ms: float | None,
        total_latency_ms: float | None,
        tool_latency_ms: float | None,
        retrieval_latency_ms: float | None,
        model_latency_ms: float | None,
        peak_memory_mb: float | None,
        cpu_time_ms: float | None,
    ) -> list[MetricSample]:
        samples: list[MetricSample] = []
        for metric_id, name, value in (
            ("startup_ms", "startup", startup_ms),
            ("readiness_ms", "readiness", readiness_ms),
            ("ttfe_ms", "time_to_first_event", ttfe_ms),
            ("ttfc_ms", "time_to_first_content", ttfc_ms),
            ("total_latency_ms", "total_latency", total_latency_ms),
            ("tool_latency_ms", "tool_latency", tool_latency_ms),
            ("retrieval_latency_ms", "retrieval_latency", retrieval_latency_ms),
            ("model_latency_ms", "model_latency", model_latency_ms),
            ("peak_memory_mb", "peak_memory", peak_memory_mb),
            ("cpu_time_ms", "cpu_time", cpu_time_ms),
        ):
            samples.append(
                MetricSample(
                    metric_id=metric_id,
                    name=name,
                    value=float(value) if value is not None else 0.0,
                    unit="ms" if metric_id.endswith("ms") else "mb",
                    available=value is not None,
                    source="collector",
                )
            )
        return samples


class CostCollector:
    """Versioned fixture pricing; never guesses unknown prices."""

    PRICING = {
        "openai:gpt-4o-mini": {"input": 0.15e-6, "output": 0.6e-6, "cached": 0.075e-6},
        "fixture:deterministic": {"input": 0.0, "output": 0.0, "cached": 0.0},
    }

    def __init__(self, *, pricing_model_id: str = "fixture-v1") -> None:
        self.pricing_model_id = pricing_model_id

    def estimate(
        self,
        *,
        provider: str,
        model: str,
        tokens_in: int | None,
        tokens_out: int | None,
        cached_tokens: int | None,
    ) -> dict[str, Any]:
        key = f"{provider}:{model}"
        price = self.PRICING.get(key)
        if price is None:
            return {
                "provider": provider,
                "model": model,
                "estimated_cost": None,
                "status": UNAVAILABLE,
                "reason": "unknown pricing model; not guessed",
                "pricing_model_id": self.pricing_model_id,
            }
        if tokens_in is None or tokens_out is None:
            return {
                "provider": provider,
                "model": model,
                "estimated_cost": None,
                "status": UNAVAILABLE,
                "reason": "usage not reported by provider",
                "pricing_model_id": self.pricing_model_id,
            }
        cached = cached_tokens or 0
        cost = (
            tokens_in * price["input"]
            + cached * price["cached"]
            + tokens_out * price["output"]
        )
        return {
            "provider": provider,
            "model": model,
            "tokens_in": tokens_in,
            "tokens_out": tokens_out,
            "cached_tokens": cached,
            "estimated_cost": round(cost, 6),
            "status": "ESTIMATED",
            "pricing_model_id": self.pricing_model_id,
        }
