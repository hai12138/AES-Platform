"""Operation Handle store: typed, expiring, scoped cross-call state (S11 §4/§9)."""

from __future__ import annotations

import threading
import time
import uuid
from typing import Any

from aes_mcp.errors import InvalidInputError, NotFoundError
from aes_mcp.model import OperationHandle


class OperationHandleStore:
    """In-memory handle store; persistent handles are mirrored by the repository."""

    def __init__(self, *, default_ttl: float = 3600.0) -> None:
        self._default_ttl = default_ttl
        self._handles: dict[str, OperationHandle] = {}
        self._lock = threading.Lock()

    @staticmethod
    def _new_id() -> str:
        return "HANDLE-" + uuid.uuid4().hex[:16].upper()

    def create(
        self,
        *,
        handle_type: str,
        created_by: str,
        scope: list[str] | None = None,
        payload: dict[str, Any] | None = None,
        ttl: float | None = None,
    ) -> OperationHandle:
        handle = OperationHandle(
            handle_id=self._new_id(),
            handle_type=handle_type,
            created_by=created_by,
            scope=scope or [],
            expires_at=time.time() + (ttl if ttl is not None else self._default_ttl),
            payload=payload or {},
        )
        with self._lock:
            self._handles[handle.handle_id] = handle
        return handle

    def get(self, handle_id: str, *, require_type: str = "") -> OperationHandle:
        with self._lock:
            handle = self._handles.get(handle_id)
        if handle is None:
            raise NotFoundError(f"operation handle {handle_id} not found")
        if handle.expires_at and handle.expires_at < time.time():
            self.delete(handle_id)
            raise NotFoundError(f"operation handle {handle_id} has expired")
        if require_type and handle.handle_type != require_type:
            raise InvalidInputError(
                f"handle type mismatch: expected {require_type}, got {handle.handle_type}"
            )
        return handle

    def delete(self, handle_id: str) -> None:
        with self._lock:
            self._handles.pop(handle_id, None)

    def list(self) -> list[dict[str, Any]]:
        with self._lock:
            return [
                {
                    "handle_id": h.handle_id,
                    "handle_type": h.handle_type,
                    "created_by": h.created_by,
                    "scope": h.scope,
                    "expires_at": h.expires_at,
                }
                for h in self._handles.values()
            ]
