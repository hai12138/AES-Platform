"""Unit tests for structured logging and redaction."""

from __future__ import annotations

import io
import json

from aes_core.logging.structured import configure_logging, get_logger, set_trace_id


def test_json_logging_with_redaction() -> None:
    buffer = io.StringIO()
    configure_logging(level="INFO", fmt="json", stream=buffer)
    set_trace_id("trace-123")
    logger = get_logger("tests.logging")
    logger.event("source_synced", source_id="ai-agent-book", api_key="sk-super-secret")
    set_trace_id(None)
    record = json.loads(buffer.getvalue().strip())
    assert record["event"] == "source_synced"
    assert record["trace_id"] == "trace-123"
    assert record["level"] == "INFO"
    assert record["source_id"] == "ai-agent-book"
    assert record["api_key"] == "<redacted>"
    assert "sk-super-secret" not in buffer.getvalue()


def test_plain_logging_fallback() -> None:
    buffer = io.StringIO()
    configure_logging(level="INFO", fmt="text", stream=buffer)
    logger = get_logger("tests.plain")
    logger.info("hello %s", "world")
    assert "hello world" in buffer.getvalue()
