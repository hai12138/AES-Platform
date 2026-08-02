"""Deterministic trace collection with redaction."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from aes_evaluation.model.enums import TraceEventType
from aes_evaluation.model.types import TraceEvent
from aes_evaluation.util import redact, stable_hash


def _utcnow() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


class TraceCollector:
    def __init__(self, *, run_id: str, case_run_id: str) -> None:
        self.run_id = run_id
        self.case_run_id = case_run_id
        self._events: list[TraceEvent] = []
        self._sequence = 0

    def record(
        self,
        *,
        event_type: TraceEventType,
        actor: str,
        operation: str,
        input_summary: str = "",
        output_summary: str = "",
        duration_ms: float = 0.0,
        status: str = "ok",
        correlation_id: str = "",
        parent_event_id: str = "",
        artifact_refs: list[str] | None = None,
        redaction: str = "",
    ) -> TraceEvent:
        self._sequence += 1
        event_id = stable_hash(
            self.run_id, self.case_run_id, str(self._sequence),
            event_type.value, operation, length=16,
        )
        event = TraceEvent(
            event_id=event_id,
            sequence=self._sequence,
            event_type=event_type,
            actor=actor,
            operation=operation,
            input_summary=redact(input_summary),
            output_summary=redact(output_summary),
            duration_ms=round(duration_ms, 3),
            status=status,
            correlation_id=correlation_id,
            parent_event_id=parent_event_id,
            artifact_refs=artifact_refs or [],
            redaction=redaction,
            timestamp=_utcnow(),
        )
        self._events.append(event)
        return event

    @property
    def events(self) -> list[TraceEvent]:
        return list(self._events)

    def completeness(self, expected_types: list[TraceEventType]) -> float:
        if not expected_types:
            return 1.0
        found = {event.event_type for event in self._events}
        return sum(1 for event_type in expected_types if event_type in found) / len(
            expected_types
        )
