"""Long-running operation manager (S13 §11)."""

from __future__ import annotations

import threading
import time
import uuid
from datetime import datetime, timezone
from typing import Any


def _new_id(prefix: str) -> str:
    return f"{prefix}-" + uuid.uuid4().hex[:12].upper()


class OperationManager:
    """Tracks long-running operations with progress, cancellation and idempotency."""

    STATUSES = (
        "PLANNED", "WAITING_APPROVAL", "QUEUED", "RUNNING", "CANCELLING",
        "CANCELLED", "COMPLETED", "PARTIAL", "BLOCKED", "FAILED",
    )

    def __init__(self) -> None:
        self._operations: dict[str, dict[str, Any]] = {}
        self._lock = threading.Lock()

    def create(
        self,
        *,
        operation_type: str,
        cancellable: bool = False,
        approval_required: bool = False,
        idempotency_key: str = "",
    ) -> dict[str, Any]:
        if idempotency_key:
            with self._lock:
                for operation in self._operations.values():
                    if operation.get("idempotency_key") == idempotency_key:
                        return operation
        operation = {
            "operation_id": _new_id("OP"),
            "operation_type": operation_type,
            "status": "PLANNED",
            "progress": 0.0,
            "current_step": "",
            "started_at": "",
            "completed_at": "",
            "cancellable": cancellable,
            "approval_required": approval_required,
            "approval_granted": False,
            "result_ref": "",
            "error": "",
            "warnings": [],
            "trace_id": _new_id("TRC"),
            "idempotency_key": idempotency_key,
        }
        with self._lock:
            self._operations[operation["operation_id"]] = operation
        return operation

    def get(self, operation_id: str) -> dict[str, Any] | None:
        with self._lock:
            operation = self._operations.get(operation_id)
            return dict(operation) if operation else None

    def list(self) -> list[dict[str, Any]]:
        with self._lock:
            return [dict(op) for op in self._operations.values()]

    def transition(
        self,
        operation_id: str,
        status: str,
        *,
        progress: float | None = None,
        step: str = "",
        error: str = "",
    ) -> dict[str, Any]:
        if status not in self.STATUSES:
            raise ValueError(f"unknown operation status {status!r}")
        with self._lock:
            operation = self._operations.get(operation_id)
            if operation is None:
                raise KeyError(f"unknown operation {operation_id}")
            operation["status"] = status
            if progress is not None:
                operation["progress"] = progress
            if step:
                operation["current_step"] = step
            if error:
                operation["error"] = error
            if status in ("QUEUED", "RUNNING") and not operation["started_at"]:
                operation["started_at"] = datetime.now(timezone.utc).isoformat()
            if status in ("COMPLETED", "CANCELLED", "FAILED", "BLOCKED", "PARTIAL"):
                operation["completed_at"] = datetime.now(timezone.utc).isoformat()
            if status == "CANCELLED":
                operation["cancellable"] = False
            return dict(operation)

    def approve(self, operation_id: str) -> dict[str, Any]:
        with self._lock:
            operation = self._operations.get(operation_id)
            if operation is None:
                raise KeyError(f"unknown operation {operation_id}")
            operation["approval_granted"] = True
            operation["status"] = "QUEUED"
            return dict(operation)

    def cancel(self, operation_id: str) -> dict[str, Any]:
        with self._lock:
            operation = self._operations.get(operation_id)
            if operation is None:
                raise KeyError(f"unknown operation {operation_id}")
            if not operation["cancellable"]:
                raise ValueError(f"operation {operation_id} is not cancellable")
            operation["status"] = "CANCELLING"
            return dict(operation)
