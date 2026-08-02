"""S9 trace collection: redaction, ordering, completeness."""

from __future__ import annotations

from aes_evaluation.execution.trace import TraceCollector
from aes_evaluation.model.enums import TraceEventType


def test_trace_events_ordered_and_redacted() -> None:
    trace = TraceCollector(run_id="R", case_run_id="C")
    trace.record(
        event_type=TraceEventType.TOOL_CALL, actor="agent",
        operation="tool.call", input_summary="api_key=sk-abcdefghijklmnopqrstuvwx",
    )
    trace.record(
        event_type=TraceEventType.SYSTEM_RESPONSE, actor="agent",
        operation="response", output_summary="hello",
    )
    events = trace.events
    assert events[0].sequence == 1
    assert events[1].sequence == 2
    assert "sk-abcdefghijklmnopqrstuvwx" not in events[0].input_summary
    assert "sk-" in events[0].redaction or "***" in events[0].input_summary


def test_trace_completeness() -> None:
    trace = TraceCollector(run_id="R", case_run_id="C")
    trace.record(event_type=TraceEventType.USER_INPUT, actor="e", operation="in")
    assert trace.completeness([TraceEventType.USER_INPUT]) == 1.0
    assert trace.completeness(
        [TraceEventType.USER_INPUT, TraceEventType.SYSTEM_RESPONSE]
    ) == 0.5
    assert trace.completeness([]) == 1.0


def test_trace_event_ids_stable() -> None:
    first = TraceCollector(run_id="R", case_run_id="C")
    second = TraceCollector(run_id="R", case_run_id="C")
    e1 = first.record(event_type=TraceEventType.ERROR, actor="a", operation="x")
    e2 = second.record(event_type=TraceEventType.ERROR, actor="a", operation="x")
    assert e1.event_id == e2.event_id
