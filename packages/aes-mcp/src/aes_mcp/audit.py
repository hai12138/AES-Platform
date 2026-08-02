"""Audit logging for every MCP invocation (S11 §7)."""

from __future__ import annotations

import threading
from typing import Any, Callable

from aes_mcp.envelope import RedactionPolicy


class AuditLogger:
    """Records one audit row per invocation; never stores secrets."""

    def __init__(
        self,
        *,
        sink: Callable[[dict[str, Any]], None] | None = None,
        redactor: RedactionPolicy | None = None,
    ) -> None:
        self._sink = sink
        self._redactor = redactor or RedactionPolicy()
        self._lock = threading.Lock()
        self._records: list[dict[str, Any]] = []

    def record(
        self,
        *,
        trace_id: str,
        host: str,
        adapter: str,
        tool: str,
        permission_decision: str,
        request_id: str = "",
        extra: dict[str, Any] | None = None,
    ) -> None:
        entry: dict[str, Any] = {
            "trace_id": trace_id,
            "request_id": request_id,
            "host": host,
            "adapter": adapter,
            "tool": tool,
            "permission_decision": permission_decision,
        }
        if extra:
            entry.update(extra)
        entry = self._redactor.redact(entry)
        with self._lock:
            self._records.append(entry)
        if self._sink is not None:
            try:
                self._sink(entry)
            except Exception:
                pass

    def records(self) -> list[dict[str, Any]]:
        with self._lock:
            return list(self._records)

    def clear(self) -> None:
        with self._lock:
            self._records.clear()
