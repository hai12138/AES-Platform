"""Runtime findings builder (separate domain from S8 static findings)."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from aes_evaluation.model.enums import RuntimeFindingStatus
from aes_evaluation.model.types import RuntimeFinding
from aes_evaluation.util import stable_hash


def _utcnow() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class RuntimeFindingBuilder:
    def build(
        self,
        *,
        evaluation_run_id: str,
        case_run_id: str,
        rule_id: str,
        rule_version: str,
        status: RuntimeFindingStatus,
        severity: str,
        confidence: float,
        title: str,
        message: str,
        trace_events: list[str] | None = None,
        artifacts: list[str] | None = None,
        metrics: list[str] | None = None,
        gate_results: list[str] | None = None,
        risk: str = "",
        remediation: str = "",
    ) -> RuntimeFinding:
        finding_id = stable_hash(
            evaluation_run_id, case_run_id, rule_id, rule_version, status.value,
            message, length=20,
        )
        return RuntimeFinding(
            runtime_finding_id=finding_id,
            evaluation_run_id=evaluation_run_id,
            case_run_id=case_run_id,
            rule_id=rule_id,
            rule_version=rule_version,
            status=status,
            severity=severity,
            confidence=confidence,
            title=title,
            message=message,
            trace_events=trace_events or [],
            artifacts=artifacts or [],
            metrics=metrics or [],
            gate_results=gate_results or [],
            risk=risk,
            remediation=remediation,
            detected_at=_utcnow(),
        )
