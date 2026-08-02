"""S11 unit tests: envelope, permissions, handles, protocol compatibility."""

from __future__ import annotations

import time

import pytest

from aes_mcp.approval import ApprovalBridge, ApprovalGate
from aes_mcp.envelope import RedactionPolicy, ResultEnvelope
from aes_mcp.errors import (
    ApprovalRequiredError,
    BlockedError,
    NotFoundError,
    ResultStatus,
)
from aes_mcp.handles import OperationHandleStore
from aes_mcp.model import PermissionClass, ToolSpec
from aes_mcp.protocol import ProtocolCompatibilityLayer
from aes_mcp.version import LATEST_PROTOCOL_VERSION, LEGACY_PROTOCOL_VERSION, PROTOCOL_VERSIONS


def _tool(permission: str, tool_id: str = "t") -> ToolSpec:
    return ToolSpec(
        tool_id=tool_id,
        version="1.0",
        title="t",
        description="d",
        permission_class=permission,
        input_schema={"type": "object", "properties": {}, "required": []},
        output_schema={"type": "object"},
    )


def test_result_status_vocabulary() -> None:
    assert [s.value for s in ResultStatus] == [
        "SUCCESS", "PARTIAL", "REVIEW_REQUIRED", "APPROVAL_REQUIRED", "BLOCKED",
        "NOT_SUPPORTED", "NOT_FOUND", "INVALID_INPUT", "TIMEOUT", "CANCELLED", "ERROR",
    ]


def test_envelope_shape_and_completion() -> None:
    envelope = ResultEnvelope(tool_id="aes_standard_list", tool_version="1.0")
    envelope.complete({"rules": []})
    data = envelope.to_dict()
    assert data["tool_id"] == "aes_standard_list"
    assert data["status"] == "SUCCESS"
    assert data["trace_id"].startswith("TRC-")
    assert data["request_id"].startswith("REQ-")
    assert data["result"] == {"rules": []}
    assert data["approval_required"] is False


def test_envelope_from_error_keeps_status() -> None:
    envelope = ResultEnvelope.from_error(
        ApprovalRequiredError("approve first"), tool_id="t", tool_version="1"
    )
    assert envelope.status == "APPROVAL_REQUIRED"
    assert envelope.approval_required is True


def test_redaction_hides_secrets() -> None:
    redactor = RedactionPolicy()
    payload = {
        "token": "sk-abcdefghijklmnopqrstuvwxyz123456",
        "config": {"api_key": "ghp_abcdefghijklmnopqrstuvwxyz1234567890"},
        "ok": "plain text",
    }
    redacted = redactor.redact(payload)
    joined = str(redacted)
    assert "[REDACTED]" in joined
    assert "sk-abcdefghijklmnopqrstuvwxyz123456" not in joined
    assert "ghp_abcdefghijklmnopqrstuvwxyz1234567890" not in joined


def test_permission_class_gating() -> None:
    bridge = ApprovalBridge()
    assert bridge.authorize(_tool(PermissionClass.READ_ONLY)) == "ALLOWED"
    assert bridge.authorize(_tool(PermissionClass.ANALYSIS)) == "ALLOWED"
    assert bridge.authorize(_tool(PermissionClass.PLAN)) == "ALLOWED"
    with pytest.raises(ApprovalRequiredError):
        bridge.authorize(_tool(PermissionClass.STATE_CHANGE))
    with pytest.raises(ApprovalRequiredError):
        bridge.authorize(_tool(PermissionClass.EXECUTION))
    with pytest.raises(BlockedError):
        bridge.authorize(_tool(PermissionClass.ADMIN))
    assert bridge.authorize(_tool(PermissionClass.STATE_CHANGE), approval_token="ok") == "APPROVED"


def test_approval_gate_static() -> None:
    blocked = ApprovalGate.decision(_tool(PermissionClass.STATE_CHANGE))
    assert blocked["allowed"] is False
    assert blocked["status"] == "APPROVAL_REQUIRED"
    allowed = ApprovalGate.decision(_tool(PermissionClass.READ_ONLY))
    assert allowed["allowed"] is True


def test_handle_store_expiry_and_type() -> None:
    store = OperationHandleStore(default_ttl=0.05)
    handle = store.create(handle_type="evaluation", created_by="test", scope=["execute"])
    assert handle.handle_id.startswith("HANDLE-")
    assert store.get(handle.handle_id, require_type="evaluation").handle_id == handle.handle_id
    with pytest.raises(Exception) as excinfo:
        store.get(handle.handle_id, require_type="experiment")
    assert "handle type mismatch" in str(excinfo.value)
    time.sleep(0.1)
    with pytest.raises(NotFoundError):
        store.get(handle.handle_id)
    assert store.list() == []


def test_protocol_compatibility_matrix() -> None:
    layer = ProtocolCompatibilityLayer()
    assert layer.supported_versions() == [LATEST_PROTOCOL_VERSION, LEGACY_PROTOCOL_VERSION]
    layer.negotiate(LEGACY_PROTOCOL_VERSION)
    assert layer.record().negotiated == LEGACY_PROTOCOL_VERSION
    matrix = layer.capability_matrix()
    assert matrix["tools"] == "SUPPORTED"
    assert matrix["tasks"] == "UNSUPPORTED_BY_SDK"
    assert layer.feature_supported("tools")
    assert not layer.feature_supported("tasks")
    diagnostics = layer.diagnostics()
    assert diagnostics["protocol"]["supported"] == list(PROTOCOL_VERSIONS)
    assert diagnostics["legacy_deprecations"][0]["status"] == "DEPRECATED"
