"""Core value objects for the AES MCP server (S11)."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any

from aes_mcp.errors import ResultStatus


class PermissionClass(str, Enum):
    READ_ONLY = "READ_ONLY"
    ANALYSIS = "ANALYSIS"
    PLAN = "PLAN"
    STATE_CHANGE = "STATE_CHANGE"
    EXECUTION = "EXECUTION"
    ADMIN = "ADMIN"


@dataclass(frozen=True)
class ToolSpec:
    tool_id: str
    version: str
    title: str
    description: str
    permission_class: str
    input_schema: dict[str, Any]
    output_schema: dict[str, Any]
    required_capabilities: list[str] = field(default_factory=list)
    path_scope: str = "none"
    network_scope: str = "none"
    approval_policy: str = "auto"
    timeout: float = 60.0
    concurrency_limit: int = 8
    idempotency: str = "safe"
    side_effects: list[str] = field(default_factory=list)
    audit_policy: str = "full"


@dataclass(frozen=True)
class ResourceSpec:
    uri: str
    name: str
    description: str
    mime_type: str = "application/json"
    versioned: bool = True


@dataclass(frozen=True)
class PromptSpec:
    prompt_id: str
    title: str
    description: str
    arguments: dict[str, str] = field(default_factory=dict)
    workflow_ref: str = ""
    skill_ref: str = ""


@dataclass(frozen=True)
class OperationHandle:
    handle_id: str
    handle_type: str
    created_by: str
    scope: list[str] = field(default_factory=list)
    expires_at: float = 0.0
    payload: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class ExtensionCapability:
    extension_id: str
    status: str
    notes: str = ""


EXTENSION_CAPABILITIES = {
    "tasks": ExtensionCapability("tasks", "UNSUPPORTED_BY_SDK", "official SDK has no complete Tasks implementation"),
    "apps": ExtensionCapability("apps", "MODELED_ONLY", "capability modeled; not a S11 deliverable"),
    "custom": ExtensionCapability("custom", "INTERFACE_ONLY", "formal extension interface reserved"),
}
