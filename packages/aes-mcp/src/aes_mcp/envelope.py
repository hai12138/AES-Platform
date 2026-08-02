"""Result Envelope construction, serialization and redaction (S11 §13)."""

from __future__ import annotations

import hashlib
import re
import time
import uuid
from datetime import datetime, timezone
from typing import Any

from aes_mcp.errors import McpError, ResultStatus

_SECRET_PATTERNS = (
    re.compile(r"(?i)(password|passwd|secret|token|api[_-]?key|authorization|bearer)\s*[:=]\s*\S+"),
    re.compile(r"(?i)sk-[A-Za-z0-9_-]{16,}"),
    re.compile(r"(?i)gh[pousr]_[A-Za-z0-9]{20,}"),
)


def new_trace_id() -> str:
    return "TRC-" + uuid.uuid4().hex[:16].upper()


def new_request_id() -> str:
    return "REQ-" + uuid.uuid4().hex[:12].upper()


def _utcnow() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


class RedactionPolicy:
    """Redact secret-looking values from any payload before logging/storage."""

    def __init__(self, patterns: tuple[re.Pattern[str], ...] = _SECRET_PATTERNS) -> None:
        self.patterns = patterns

    def redact(self, value: Any) -> Any:
        if isinstance(value, str):
            return self._redact_string(value)
        if isinstance(value, dict):
            return {str(k): self.redact(v) for k, v in value.items()}
        if isinstance(value, list):
            return [self.redact(v) for v in value]
        return value

    def _redact_string(self, text: str) -> str:
        result = text
        for pattern in self.patterns:
            def _repl(match: re.Match[str]) -> str:
                matched = match.group(0)
                for separator in ("=", ":"):
                    if separator in matched:
                        key, _ = matched.split(separator, 1)
                        return f"{key}{separator} [REDACTED]"
                return "[REDACTED]"

            result = pattern.sub(_repl, result)
        return result

    @staticmethod
    def content_hash(value: Any) -> str:
        payload = value if isinstance(value, str) else str(value)
        return hashlib.sha256(payload.encode("utf-8", errors="replace")).hexdigest()


class ResultEnvelope:
    """Unified MCP tool result envelope."""

    def __init__(
        self,
        *,
        tool_id: str,
        tool_version: str,
        status: ResultStatus | str = ResultStatus.SUCCESS,
        result: Any = None,
        request_id: str = "",
        trace_id: str = "",
        warnings: list[str] | None = None,
        diagnostics: list[dict[str, Any]] | None = None,
        artifacts: list[dict[str, Any]] | None = None,
        citations: list[dict[str, Any]] | None = None,
        approval_required: bool = False,
        operation_handle: dict[str, Any] | None = None,
    ) -> None:
        self.tool_id = tool_id
        self.tool_version = tool_version
        self.status = status.value if isinstance(status, ResultStatus) else status
        self.result = result
        self.request_id = request_id or new_request_id()
        self.trace_id = trace_id or new_trace_id()
        self.warnings = warnings or []
        self.diagnostics = diagnostics or []
        self.artifacts = artifacts or []
        self.citations = citations or []
        self.approval_required = approval_required
        self.operation_handle = operation_handle
        self.started_at = _utcnow()
        self.completed_at = self.started_at

    @classmethod
    def from_error(cls, error: McpError, *, tool_id: str, tool_version: str) -> "ResultEnvelope":
        return cls(
            tool_id=tool_id,
            tool_version=tool_version,
            status=error.status,
            result=None,
            diagnostics=[error.to_dict()],
            approval_required=error.status == ResultStatus.APPROVAL_REQUIRED,
        )

    def to_dict(self, *, redactor: RedactionPolicy | None = None) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "request_id": self.request_id,
            "trace_id": self.trace_id,
            "tool_id": self.tool_id,
            "tool_version": self.tool_version,
            "status": self.status,
            "result": self.result,
            "warnings": self.warnings,
            "diagnostics": self.diagnostics,
            "artifacts": self.artifacts,
            "citations": self.citations,
            "approval_required": self.approval_required,
            "operation_handle": self.operation_handle,
            "started_at": self.started_at,
            "completed_at": self.completed_at,
        }
        if redactor is not None:
            payload = redactor.redact(payload)
        return payload

    def complete(self, result: Any = None) -> "ResultEnvelope":
        if result is not None:
            self.result = result
        self.completed_at = _utcnow()
        return self

    def elapsed_ms(self) -> float:
        start = datetime.fromisoformat(self.started_at)
        end = datetime.fromisoformat(self.completed_at)
        return (end - start).total_seconds() * 1000.0


def content_hash(value: Any) -> str:
    return RedactionPolicy.content_hash(value)
