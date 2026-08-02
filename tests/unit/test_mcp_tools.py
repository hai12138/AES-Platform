"""S11 unit tests: tool registry, validation and authorization."""

from __future__ import annotations

import pytest
from jsonschema import ValidationError

from aes_mcp.approval import ApprovalBridge
from aes_mcp.errors import ResultStatus
from aes_mcp.model import PermissionClass
from aes_mcp.tools import ALL_TOOL_SPECS, HANDLERS, ToolContext, ToolRegistry


def test_all_required_tools_registered() -> None:
    tool_ids = {spec.tool_id for spec in ALL_TOOL_SPECS}
    required = {
        "aes_standard_list", "aes_standard_get", "aes_standard_resolve", "aes_standard_diff",
        "aes_profile_list", "aes_profile_get", "aes_profile_resolve",
        "aes_knowledge_search", "aes_knowledge_get", "aes_knowledge_context",
        "aes_source_get", "aes_source_trace", "aes_evidence_path",
        "aes_experiment_list", "aes_experiment_get", "aes_experiment_status",
        "aes_experiment_prepare_plan", "aes_experiment_run", "aes_experiment_result",
        "aes_project_inspect", "aes_project_inventory", "aes_project_profiles",
        "aes_project_validate", "aes_audit_get", "aes_audit_compare",
        "aes_evaluation_plan", "aes_evaluation_run", "aes_evaluation_status",
        "aes_evaluation_get", "aes_assurance_report",
        "aes_workflow_list", "aes_workflow_get",
        "aes_skill_list", "aes_skill_get", "aes_skill_validate", "aes_skill_test",
        "aes_host_detect", "aes_host_capabilities", "aes_integration_plan", "aes_integration_status",
    }
    assert required <= tool_ids
    assert len(tool_ids) >= 40
    assert HANDLERS.keys() == tool_ids


def test_forbidden_tools_absent() -> None:
    forbidden = {
        "run_arbitrary_command", "read_arbitrary_file", "write_arbitrary_file",
        "execute_python", "execute_shell", "delete_any_path", "modify_any_config",
        "install_any_package", "clone_any_repository",
    }
    tool_ids = {spec.tool_id for spec in ALL_TOOL_SPECS}
    assert forbidden.isdisjoint(tool_ids)


def test_approval_required_tools_gated() -> None:
    registry = ToolRegistry(_StubServices(), approval_bridge=ApprovalBridge())
    for tool_id in ("aes_experiment_run", "aes_evaluation_run"):
        args = {"experiment_id": "x"} if tool_id == "aes_experiment_run" else {"project_path": "."}
        envelope = registry.call(tool_id, args, ToolContext())
        assert envelope.status in ("APPROVAL_REQUIRED", "BLOCKED")


def test_read_only_tool_allowed_and_validated() -> None:
    registry = ToolRegistry(_StubServices(), approval_bridge=ApprovalBridge())
    envelope = registry.call("aes_standard_list", {"status": "RELEASED"}, ToolContext())
    assert envelope.status == "SUCCESS"
    invalid = registry.call("aes_standard_list", {"bogus": 1}, ToolContext())
    assert invalid.status == "INVALID_INPUT"


def test_unknown_tool_returns_not_found() -> None:
    registry = ToolRegistry(_StubServices())
    envelope = registry.call("aes_does_not_exist", {}, ToolContext())
    assert envelope.status == "NOT_FOUND"


def test_every_tool_has_input_schema_without_free_shell() -> None:
    for spec in ALL_TOOL_SPECS:
        assert spec.input_schema.get("type") == "object"
        props = spec.input_schema.get("properties", {})
        for name in ("command", "shell", "script", "sql", "executable"):
            assert name not in props, f"{spec.tool_id} accepts {name}"


def test_project_tools_require_configured_root() -> None:
    registry = ToolRegistry(_StubServices())
    envelope = registry.call(
        "aes_project_inspect",
        {"project_path": str(__import__("pathlib").Path.cwd())},
        ToolContext(allowed_roots=[]),
    )
    assert envelope.status == "BLOCKED"
    assert "no project roots" in envelope.diagnostics[0]["message"]


class _StubServices:
    """Minimal stand-in for AesServices used by pure registry tests."""

    integration_backend = None

    def __getattr__(self, name: str):
        class _Stub:
            def __init__(self):
                self.__dict__["_name"] = name

            def __call__(self, *args, **kwargs):
                return {"ok": True}

            def __getattr__(self, key):
                return _Stub()

        return _Stub()
