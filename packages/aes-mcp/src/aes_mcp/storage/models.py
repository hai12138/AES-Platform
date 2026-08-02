"""SQLAlchemy models for the S11 mcp_* tables (created by migration 0011)."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import DateTime, Float, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from aes_storage.models.base import Base


class McpServerVersionModel(Base):
    __tablename__ = "mcp_server_versions"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    server_version: Mapped[str] = mapped_column(String(32), nullable=False)
    sdk_version: Mapped[str] = mapped_column(String(32), nullable=False)
    protocol_versions: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)


class McpProtocolCapabilityModel(Base):
    __tablename__ = "mcp_protocol_capabilities"
    __table_args__ = (
        UniqueConstraint("protocol_version", "capability_id", name="uq_mcp_protocol_capability"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    protocol_version: Mapped[str] = mapped_column(String(32), nullable=False)
    capability_id: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    notes: Mapped[str] = mapped_column(Text, nullable=False, default="")


class McpToolRegistryModel(Base):
    __tablename__ = "mcp_tool_registry"
    __table_args__ = (
        UniqueConstraint("tool_id", "version", name="uq_mcp_tool_version"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    tool_id: Mapped[str] = mapped_column(String(64), nullable=False)
    version: Mapped[str] = mapped_column(String(32), nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    permission_class: Mapped[str] = mapped_column(String(32), nullable=False)
    input_schema: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    path_scope: Mapped[str] = mapped_column(String(64), nullable=False, default="none")
    network_scope: Mapped[str] = mapped_column(String(64), nullable=False, default="none")
    approval_policy: Mapped[str] = mapped_column(String(32), nullable=False, default="auto")
    enabled: Mapped[bool] = mapped_column(default=True)


class McpResourceRegistryModel(Base):
    __tablename__ = "mcp_resource_registry"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    uri: Mapped[str] = mapped_column(String(255), nullable=False, unique=True)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    mime_type: Mapped[str] = mapped_column(String(64), nullable=False, default="application/json")
    versioned: Mapped[bool] = mapped_column(default=True)


class McpPromptRegistryModel(Base):
    __tablename__ = "mcp_prompt_registry"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    prompt_id: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    title: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    workflow_ref: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    arguments: Mapped[str] = mapped_column(Text, nullable=False, default="{}")


class McpInvocationModel(Base):
    __tablename__ = "mcp_invocations"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    request_id: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    trace_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    host: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    adapter: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    tool_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    permission_decision: Mapped[str] = mapped_column(String(32), nullable=False, default="")
    protocol_version: Mapped[str] = mapped_column(String(32), nullable=False, default="")
    elapsed_ms: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)


class McpOperationHandleModel(Base):
    __tablename__ = "mcp_operation_handles"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    handle_id: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    handle_type: Mapped[str] = mapped_column(String(64), nullable=False)
    created_by: Mapped[str] = mapped_column(String(64), nullable=False)
    scope: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    expires_at: Mapped[float] = mapped_column(Float, nullable=False)
    payload: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)


class McpAuthorizationDecisionModel(Base):
    __tablename__ = "mcp_authorization_decisions"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    invocation_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("mcp_invocations.request_id", ondelete="CASCADE"),
        nullable=False, index=True,
    )
    tool_id: Mapped[str] = mapped_column(String(64), nullable=False)
    decision: Mapped[str] = mapped_column(String(32), nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)


class McpDiagnosticModel(Base):
    __tablename__ = "mcp_diagnostics"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    trace_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    diagnostic_type: Mapped[str] = mapped_column(String(32), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False, default="")
    payload: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
