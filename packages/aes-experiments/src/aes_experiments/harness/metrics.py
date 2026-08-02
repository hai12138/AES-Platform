"""Metric collection: built-in metrics + structured metrics file (S5)."""

from __future__ import annotations

import json
import time
from pathlib import Path

from aes_experiments.harness.base import RunOutcome, Workspace
from aes_experiments.model import ExperimentManifest, MetricResult


class JsonMetricCollector:
    """Collects built-in metrics and a structured metrics.json from the workspace."""

    METRICS_FILENAME = "metrics.json"

    def collect(
        self,
        manifest: ExperimentManifest,
        workspace: Workspace,
        outcome: RunOutcome,
    ) -> list[MetricResult]:
        metrics: list[MetricResult] = [
            MetricResult(
                metric_id="exit_code",
                name="exit code",
                value=outcome.exit_code,
                unit=None,
                source="harness",
                collector="process",
            ),
            MetricResult(
                metric_id="elapsed_seconds",
                name="elapsed seconds",
                value=outcome.resource_usage.get("elapsed_seconds"),
                unit="s",
                source="harness",
                collector="process",
            ),
            MetricResult(
                metric_id="timed_out",
                name="timed out",
                value=outcome.timed_out,
                source="harness",
                collector="process",
            ),
        ]
        metrics_file = Path(workspace.root) / self.METRICS_FILENAME
        if metrics_file.exists():
            try:
                data = json.loads(metrics_file.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                data = {}
            for metric_id, payload in data.items():
                if isinstance(payload, dict):
                    metrics.append(
                        MetricResult(
                            metric_id=str(metric_id),
                            name=str(payload.get("name", metric_id)),
                            value=payload.get("value"),
                            unit=payload.get("unit"),
                            aggregation=str(payload.get("aggregation", "scalar")),
                            source=str(payload.get("source", "runner")),
                            collector="json",
                            validity=str(payload.get("validity", "valid")),
                        )
                    )
                else:
                    metrics.append(
                        MetricResult(
                            metric_id=str(metric_id),
                            name=str(metric_id),
                            value=payload,
                            collector="json",
                        )
                    )
        return metrics

    def missing_required_metrics(
        self, manifest: ExperimentManifest, metrics: list[MetricResult]
    ) -> list[str]:
        collected = {metric.metric_id for metric in metrics}
        required = {
            gate.metric_id for gate in manifest.acceptance_gates if gate.metric_id is not None
        }
        return sorted(required - collected)
