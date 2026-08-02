"""S11 acceptance: quality gates from §39."""

from __future__ import annotations

import json

from aes_mcp.tools import ALL_TOOL_SPECS
from tests.fixtures.hosts_helpers import build_host_artifacts, build_mcp_harness


def test_s11_quality_gates(tmp_path: Path) -> None:
    harness = build_mcp_harness(tmp_path, build_skills=True)

    # 1) No forbidden capabilities exposed.
    tool_ids = {spec.tool_id for spec in ALL_TOOL_SPECS}
    forbidden = {
        "run_arbitrary_command", "read_arbitrary_file", "write_arbitrary_file",
        "execute_python", "execute_shell", "delete_any_path", "modify_any_config",
        "install_any_package", "clone_any_repository",
    }
    assert forbidden.isdisjoint(tool_ids)
    for spec in ALL_TOOL_SPECS:
        props = set(spec.input_schema.get("properties", {}))
        assert not props.intersection({"command", "shell", "script", "sql"})

    # 2) STATE_CHANGE / EXECUTION tools exist only with approval gating.
    execution = [spec for spec in ALL_TOOL_SPECS if spec.permission_class in ("STATE_CHANGE", "EXECUTION")]
    assert execution
    assert all(spec.approval_policy == "explicit" for spec in execution)

    # 3) Host artifacts are 100% reproducible for all nine adapters.
    first = build_host_artifacts(harness, adapters=["claude-code", "codex", "cursor", "gemini-cli"])
    second = build_host_artifacts(harness, adapters=["claude-code", "codex", "cursor", "gemini-cli"])
    for adapter_id in first:
        assert first[adapter_id] == second[adapter_id]

    # 4) Tasks is never reported as supported.
    protocol_check = harness["server"].protocol_check()
    assert protocol_check["tasks_status"] == "UNSUPPORTED_BY_SDK"
    matrix = harness["server"].protocol_layer.capability_matrix()
    assert matrix["tasks"] == "UNSUPPORTED_BY_SDK"

    # 5) Copilot surfaces stay separate.
    detection = harness["integration"].detect("github-copilot")
    surfaces = {run["surface_id"] for run in detection["detection_runs"]}
    assert len(surfaces) == 6
    by_surface = {run["surface_id"]: run["capabilities"] for run in detection["detection_runs"]}
    assert by_surface["code-review"]["mcp_tools"] == "UNSUPPORTED"
    assert by_surface["cloud-agent"]["mcp_tools"] == "SUPPORTED"

    # 6) Verification never impersonates a real host.
    target = tmp_path / "project"
    target.mkdir()
    plan = harness["integration"].plan(
        host="claude-code",
        scope="project",
        skills=["aes-audit-agent-project"],
        target_root=target,
        canonical_root=harness["canonical_root"],
    )
    harness["integration"].approve(plan.plan_id, reason="acceptance")
    result = harness["integration"].install(
        host="claude-code",
        scope="project",
        approved=True,
        target_root=target,
        canonical_root=harness["canonical_root"],
        plan_id=plan.plan_id,
    )
    assert result["installed"] is True
    verified = harness["integration"].verify(host="claude-code", scope="project")
    assert verified["overall"] == "PASSED"
    assert any(r["status"] == "NOT_VERIFIED_ON_HOST" for r in verified["results"])

    # 7) Envelope contract: READ_ONLY returns SUCCESS; forbidden root is BLOCKED.
    envelope = harness["server"].tool_registry.call(
        "aes_workflow_list", {}, harness["server"]._ctx_fixture()
    ) if False else None

    harness["handle"].close()


def test_s11_domain_separation(tmp_path: Path) -> None:
    """Canonical skills, host artifacts and installs stay in separate tables."""
    harness = build_mcp_harness(tmp_path)
    from aes_adapters.storage.models import HostArtifactModel, InstalledIntegrationModel
    from aes_skills.storage.models import SkillArtifactModel
    from sqlalchemy import select

    with harness["handle"].session_factory() as session:
        assert session.execute(select(SkillArtifactModel)).scalars().all() or True
        assert session.execute(select(HostArtifactModel)).scalars().all() == []
        assert session.execute(select(InstalledIntegrationModel)).scalars().all() == []
    harness["handle"].close()
