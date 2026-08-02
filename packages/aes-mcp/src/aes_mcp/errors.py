"""Unified error model for the AES MCP server.

Errors are mapped to the Result Envelope status vocabulary and never expose
Python tracebacks or local absolute paths to the host.
"""

from __future__ import annotations

from enum import Enum
from typing import Any


class ResultStatus(str, Enum):
    SUCCESS = "SUCCESS"
    PARTIAL = "PARTIAL"
    REVIEW_REQUIRED = "REVIEW_REQUIRED"
    APPROVAL_REQUIRED = "APPROVAL_REQUIRED"
    BLOCKED = "BLOCKED"
    NOT_SUPPORTED = "NOT_SUPPORTED"
    NOT_FOUND = "NOT_FOUND"
    INVALID_INPUT = "INVALID_INPUT"
    TIMEOUT = "TIMEOUT"
    CANCELLED = "CANCELLED"
    ERROR = "ERROR"


class McpError(Exception):
    """Base error carrying a result status and a safe public message."""

    status = ResultStatus.ERROR

    def __init__(self, message: str, *, detail: Any = None) -> None:
        super().__init__(message)
        self.message = message
        self.detail = detail

    def to_dict(self) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "status": self.status.value,
            "message": self.message,
        }
        if self.detail is not None:
            payload["detail"] = _sanitize(self.detail)
        return payload


def _sanitize(value: Any) -> Any:
    if isinstance(value, str):
        text = value.replace("\\", "/")
        return text
    if isinstance(value, dict):
        return {str(k): _sanitize(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_sanitize(v) for v in value]
    return value


class InvalidInputError(McpError):
    status = ResultStatus.INVALID_INPUT


class NotFoundError(McpError):
    status = ResultStatus.NOT_FOUND


class ApprovalRequiredError(McpError):
    status = ResultStatus.APPROVAL_REQUIRED


class ReviewRequiredError(McpError):
    status = ResultStatus.REVIEW_REQUIRED


class BlockedError(McpError):
    status = ResultStatus.BLOCKED


class NotSupportedError(McpError):
    status = ResultStatus.NOT_SUPPORTED


class TimeoutError_(McpError):
    status = ResultStatus.TIMEOUT


class CancelledError(McpError):
    status = ResultStatus.CANCELLED


def map_service_error(exc: Exception) -> McpError:
    """Map an AES application service error to a safe McpError."""
    name = type(exc).__name__.lower()
    if "notfound" in name or "unknown" in name or "missing" in name:
        return NotFoundError(f"resource not found: {exc}")
    if "approval" in name or "require" in name:
        return ApprovalRequiredError(f"approval required: {exc}")
    if "blocked" in name or "sandbox" in name or "forbidden" in name:
        return BlockedError(f"operation blocked: {exc}")
    if "invalid" in name or "validation" in name:
        return InvalidInputError(f"invalid input: {exc}")
    return McpError(f"operation failed: {type(exc).__name__}")
