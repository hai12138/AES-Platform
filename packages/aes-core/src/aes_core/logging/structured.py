"""JSON structured logging with contextvars and sensitive-field redaction."""

from __future__ import annotations

import contextvars
import json
import logging
import sys
from datetime import datetime, timezone
from typing import Any

SENSITIVE_TOKENS = ("token", "secret", "password", "credential", "api_key", "authorization")

trace_id_var: contextvars.ContextVar[str | None] = contextvars.ContextVar("aes_trace_id", default=None)


def set_trace_id(trace_id: str | None) -> None:
    trace_id_var.set(trace_id)


def _redact(value: Any, key: str = "") -> Any:
    if isinstance(value, dict):
        return {k: _redact(v, k) for k, v in value.items()}
    if isinstance(value, list):
        return [_redact(v, key) for v in value]
    if any(token in key.lower() for token in SENSITIVE_TOKENS) and value is not None:
        return "<redacted>"
    return value


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "ts": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        trace_id = trace_id_var.get()
        if trace_id:
            payload["trace_id"] = trace_id
        extra = getattr(record, "aes_fields", None)
        if isinstance(extra, dict):
            payload.update(_redact(extra))
        if record.exc_info:
            payload["exc"] = self.formatException(record.exc_info)
        return json.dumps(payload, ensure_ascii=False)


def configure_logging(
    *,
    level: str = "INFO",
    fmt: str = "json",
    stream: Any | None = None,
) -> None:
    """Configure root logging with JSON formatting."""
    handler = logging.StreamHandler(stream or sys.stdout)
    handler.setFormatter(JsonFormatter() if fmt == "json" else logging.Formatter("%(levelname)s %(message)s"))
    root = logging.getLogger()
    root.handlers = [handler]
    root.setLevel(level.upper())


class StructuredLogger(logging.Logger):
    """Logger with an `.event()` helper and redaction."""

    def event(self, event: str, level: int = logging.INFO, **fields: Any) -> None:
        record_fields = dict(fields)
        record_fields["event"] = event
        self.log(level, event, extra={"aes_fields": _redact(record_fields)})


logging.setLoggerClass(StructuredLogger)


def get_logger(name: str) -> StructuredLogger:
    return logging.getLogger(name)  # type: ignore[return-value]
