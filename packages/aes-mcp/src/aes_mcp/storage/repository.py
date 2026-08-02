"""McpRepository: persistence for MCP server bookkeeping (S11)."""

from __future__ import annotations

import json
import uuid
from datetime import datetime
from typing import Any

from aes_storage.engine import StorageHandle
from sqlalchemy import select

from aes_mcp.storage.models import (
    McpAuthorizationDecisionModel,
    McpDiagnosticModel,
    McpInvocationModel,
    McpOperationHandleModel,
    McpProtocolCapabilityModel,
    McpServerVersionModel,
)


def _now() -> datetime:
    return datetime.now().astimezone().replace(tzinfo=None)


def _new_id(prefix: str) -> str:
    return f"{prefix}-" + uuid.uuid4().hex[:16].upper()


class McpRepository:
    def __init__(self, handle: StorageHandle) -> None:
        self.handle = handle

    def record_server_version(self, *, server_version: str, sdk_version: str, protocols: list[str]) -> str:
        record_id = _new_id("MSV")
        with self.handle.session_factory() as session:
            session.add(
                McpServerVersionModel(
                    id=record_id,
                    server_version=server_version,
                    sdk_version=sdk_version,
                    protocol_versions=json.dumps(protocols),
                    created_at=_now(),
                )
            )
            session.commit()
        return record_id

    def record_protocol_capability(self, *, protocol_version: str, capability_id: str, status: str) -> None:
        with self.handle.session_factory() as session:
            existing = session.execute(
                select(McpProtocolCapabilityModel).where(
                    McpProtocolCapabilityModel.protocol_version == protocol_version,
                    McpProtocolCapabilityModel.capability_id == capability_id,
                )
            ).scalar_one_or_none()
            if existing is None:
                session.add(
                    McpProtocolCapabilityModel(
                        id=_new_id("MPC"),
                        protocol_version=protocol_version,
                        capability_id=capability_id,
                        status=status,
                        notes="",
                    )
                )
                session.commit()

    def record_invocation(
        self,
        *,
        request_id: str,
        trace_id: str,
        host: str,
        adapter: str,
        tool_id: str,
        status: str,
        permission_decision: str,
        protocol_version: str,
        elapsed_ms: float,
    ) -> None:
        with self.handle.session_factory() as session:
            session.add(
                McpInvocationModel(
                    id=_new_id("MINV"),
                    request_id=request_id,
                    trace_id=trace_id,
                    host=host,
                    adapter=adapter,
                    tool_id=tool_id,
                    status=status,
                    permission_decision=permission_decision,
                    protocol_version=protocol_version,
                    elapsed_ms=elapsed_ms,
                    created_at=_now(),
                )
            )
            session.commit()

    def record_authorization(self, *, invocation_id: str, tool_id: str, decision: str, reason: str = "") -> None:
        with self.handle.session_factory() as session:
            session.add(
                McpAuthorizationDecisionModel(
                    id=_new_id("MAUTH"),
                    invocation_id=invocation_id,
                    tool_id=tool_id,
                    decision=decision,
                    reason=reason,
                    created_at=_now(),
                )
            )
            session.commit()

    def record_handle(
        self,
        *,
        handle_id: str,
        handle_type: str,
        created_by: str,
        scope: list[str],
        expires_at: float,
        payload: dict[str, Any],
    ) -> None:
        with self.handle.session_factory() as session:
            session.add(
                McpOperationHandleModel(
                    id=_new_id("MHND"),
                    handle_id=handle_id,
                    handle_type=handle_type,
                    created_by=created_by,
                    scope=json.dumps(scope),
                    expires_at=expires_at,
                    payload=json.dumps(payload, default=str),
                    created_at=_now(),
                )
            )
            session.commit()

    def get_handle(self, handle_id: str) -> dict[str, Any] | None:
        with self.handle.session_factory() as session:
            row = session.execute(
                select(McpOperationHandleModel).where(
                    McpOperationHandleModel.handle_id == handle_id
                )
            ).scalar_one_or_none()
            if row is None:
                return None
            return {
                "handle_id": row.handle_id,
                "handle_type": row.handle_type,
                "created_by": row.created_by,
                "scope": json.loads(row.scope),
                "expires_at": row.expires_at,
                "payload": json.loads(row.payload),
            }

    def record_diagnostic(self, *, trace_id: str, diagnostic_type: str, message: str, payload: dict[str, Any] | None = None) -> None:
        with self.handle.session_factory() as session:
            session.add(
                McpDiagnosticModel(
                    id=_new_id("MDGN"),
                    trace_id=trace_id,
                    diagnostic_type=diagnostic_type,
                    message=message,
                    payload=json.dumps(payload or {}, default=str),
                    created_at=_now(),
                )
            )
            session.commit()

    def list_invocations(self, limit: int = 50) -> list[dict[str, Any]]:
        with self.handle.session_factory() as session:
            rows = session.execute(
                select(McpInvocationModel).order_by(McpInvocationModel.created_at.desc()).limit(limit)
            ).scalars().all()
            return [
                {
                    "request_id": row.request_id,
                    "trace_id": row.trace_id,
                    "host": row.host,
                    "adapter": row.adapter,
                    "tool_id": row.tool_id,
                    "status": row.status,
                    "permission_decision": row.permission_decision,
                    "protocol_version": row.protocol_version,
                    "elapsed_ms": row.elapsed_ms,
                    "created_at": row.created_at.isoformat(),
                }
                for row in rows
            ]
