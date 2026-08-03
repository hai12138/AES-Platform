"""S11 integration: plan -> approve -> install -> verify -> upgrade -> uninstall."""

from __future__ import annotations

import json
from pathlib import Path

from aes_adapters.config import extract_managed_block
from tests.fixtures.hosts_helpers import build_mcp_harness


def test_plan_requires_approval_and_dry_run_writes_nothing(tmp_path: Path) -> None:
    harness = build_mcp_harness(tmp_path, build_skills=True)
    service = harness["integration"]
    target = tmp_path / "project"
    target.mkdir()
    plan = service.plan(
        host="claude-code",
        scope="project",
        skills=["aes-audit-agent-project"],
        target_root=target,
        canonical_root=harness["canonical_root"],
    )
    assert plan.plan_id.startswith("IPL-")
    assert plan.files_to_create
    assert plan.files_to_modify
    dry = service.install(
        host="claude-code",
        scope="project",
        approved=False,
        dry_run=True,
        target_root=target,
        canonical_root=harness["canonical_root"],
        plan_id=plan.plan_id,
    )
    assert dry["status"] == "BLOCKED"
    # No files may be written without approval.
    assert not list(target.rglob("SKILL.md"))
    harness["handle"].close()


def test_transactional_install_backup_verify_and_uninstall(tmp_path: Path) -> None:
    harness = build_mcp_harness(tmp_path, build_skills=True)
    service = harness["integration"]
    target = tmp_path / "project"
    target.mkdir()
    (target / "AGENTS.md").write_text("# My project\nuser content stays\n", encoding="utf-8")
    plan = service.plan(
        host="codex",
        scope="project",
        skills=["aes-audit-agent-project"],
        target_root=target,
        canonical_root=harness["canonical_root"],
    )
    approval = service.approve(plan.plan_id, reason="fixture test")
    result = service.install(
        host="codex",
        scope="project",
        approved=True,
        target_root=target,
        canonical_root=harness["canonical_root"],
        plan_id=plan.plan_id,
    )
    assert result["installed"] is True
    assert result["status"] == "INSTALLED"
    assert result.get("integration_id")
    assert result.get("backup_id")
    # Skill files installed.
    skill_mds = list(target.rglob("SKILL.md"))
    assert skill_mds
    # Managed block in AGENTS.md, user content preserved.
    agents = (target / "AGENTS.md").read_text(encoding="utf-8")
    assert "user content stays" in agents
    block, _ = extract_managed_block(agents, "codex")
    assert block is not None
    assert "AES-MANAGED-BEGIN:codex" in block

    verified = service.verify(host="codex", scope="project")
    assert verified["overall"] == "PASSED"
    check_ids = {r["check_id"] for r in verified["results"]}
    assert "FILES_PRESENT" in check_ids and "MANAGED_BLOCK_VALID" in check_ids
    not_verified = [r for r in verified["results"] if r["status"] == "NOT_VERIFIED_ON_HOST"]
    assert not_verified, "real-host checks must be explicitly marked not verified"

    status = service.status("codex")
    assert status["count"] == 1
    integration = status["integrations"][0]
    assert integration["host_artifact_id"]

    uninstall = service.uninstall(host="codex", scope="project", approved=True)
    assert uninstall["uninstalled"] is True
    assert not list(target.rglob("SKILL.md"))
    agents_after = (target / "AGENTS.md").read_text(encoding="utf-8")
    assert "user content stays" in agents_after
    assert "AES-MANAGED-BEGIN" not in agents_after
    assert service.status("codex")["count"] == 0
    harness["handle"].close()


def test_user_file_never_overwritten_without_approval_and_conflict_detected(tmp_path: Path) -> None:
    harness = build_mcp_harness(tmp_path, build_skills=True)
    service = harness["integration"]
    target = tmp_path / "project"
    target.mkdir()
    (target / ".mcp.json").write_text('{"mcpServers": {"aes": {}}}', encoding="utf-8")
    plan = service.plan(
        host="cursor",
        scope="project",
        skills=["aes-audit-agent-project"],
        target_root=target,
        canonical_root=harness["canonical_root"],
    )
    conflict_types = {c["type"] for c in plan.conflicts}
    assert "MCP_SERVER_EXISTS" in conflict_types
    result = service.install(
        host="cursor",
        scope="project",
        approved=False,
        target_root=target,
        canonical_root=harness["canonical_root"],
        plan_id=plan.plan_id,
    )
    assert result["status"] == "BLOCKED"
    assert json.loads((target / ".mcp.json").read_text(encoding="utf-8"))["mcpServers"]["aes"] == {}
    harness["handle"].close()


def test_structured_mcp_merge_writes_leaf_value(tmp_path: Path) -> None:
    harness = build_mcp_harness(tmp_path, build_skills=True)
    service = harness["integration"]
    target = tmp_path / "project"
    target.mkdir()
    plan = service.plan(
        host="cursor",
        scope="project",
        skills=["aes-audit-agent-project"],
        target_root=target,
        canonical_root=harness["canonical_root"],
    )
    approval = service.approve(plan.plan_id, reason="fixture")
    result = service.install(
        host="cursor",
        scope="project",
        approved=True,
        target_root=target,
        canonical_root=harness["canonical_root"],
        plan_id=plan.plan_id,
    )
    assert result["installed"] is True
    data = json.loads((target / ".mcp.json").read_text(encoding="utf-8"))
    aes_server = data["mcpServers"]["aes"]
    assert aes_server["command"] == "aes"
    assert "mcpServers" not in aes_server  # regression: no double nesting
    harness["handle"].close()


def test_repeated_detection_replaces_capability_snapshot(tmp_path: Path) -> None:
    harness = build_mcp_harness(tmp_path, build_skills=True)
    repository = harness["integration"].repository
    snapshot = {
        "host_id": "cursor",
        "surface_id": "ide",
        "detected_version": "3.12.17",
        "detection_method": "STATIC_REGISTRY",
        "capabilities": {"skills": "SUPPORTED"},
        "confidence": "LOW",
    }
    repository.save_capability_snapshot(snapshot)
    # Second detection for the same host/surface/version must upsert.
    repository.save_capability_snapshot(snapshot)
    latest = repository.latest_capability("cursor", "ide")
    assert latest is not None
    assert latest["detected_version"] == "3.12.17"
    harness["handle"].close()


def test_uninstall_removes_managed_files_that_become_empty(tmp_path: Path) -> None:
    harness = build_mcp_harness(tmp_path, build_skills=True)
    service = harness["integration"]
    target = tmp_path / "project"
    target.mkdir()
    plan = service.plan(
        host="cursor",
        scope="project",
        skills=["aes-audit-agent-project"],
        target_root=target,
        canonical_root=harness["canonical_root"],
    )
    approval = service.approve(plan.plan_id, reason="fixture")
    installed = service.install(
        host="cursor",
        scope="project",
        approved=True,
        target_root=target,
        canonical_root=harness["canonical_root"],
        plan_id=plan.plan_id,
    )
    assert installed["installed"] is True
    agents_file = target / "AGENTS.md"
    assert agents_file.exists()
    uninstall = service.uninstall(host="cursor", scope="project", approved=True)
    assert uninstall["uninstalled"] is True
    # The AGENTS.md file contained only the AES managed block, so it must be
    # removed rather than left behind as an empty file.
    assert not agents_file.exists()
    harness["handle"].close()


def test_partial_install_rolls_back(tmp_path: Path, monkeypatch) -> None:
    harness = build_mcp_harness(tmp_path, build_skills=True)
    service = harness["integration"]
    target = tmp_path / "project"
    target.mkdir()
    (target / "AGENTS.md").write_text("original\n", encoding="utf-8")
    plan = service.plan(
        host="claude-code",
        scope="project",
        skills=["aes-audit-agent-project"],
        target_root=target,
        canonical_root=harness["canonical_root"],
    )

    from aes_adapters import install as install_module

    original_write = install_module.atomic_write_text
    calls = {"n": 0}

    def failing_write(path, content):
        calls["n"] += 1
        if calls["n"] >= 3:
            raise OSError("simulated disk failure")
        return original_write(path, content)

    monkeypatch.setattr(install_module, "atomic_write_text", failing_write)
    result = service.install(
        host="claude-code",
        scope="project",
        approved=True,
        target_root=target,
        canonical_root=harness["canonical_root"],
        plan_id=plan.plan_id,
    )
    monkeypatch.undo()
    assert result["status"] == "ROLLED_BACK"
    assert (target / "AGENTS.md").read_text(encoding="utf-8") == "original\n"
    assert not list(target.rglob("SKILL.md"))
    harness["handle"].close()


def test_upgrade_preserves_history(tmp_path: Path) -> None:
    harness = build_mcp_harness(tmp_path, build_skills=True)
    service = harness["integration"]
    target = tmp_path / "project"
    target.mkdir()
    plan = service.plan(
        host="gemini-cli",
        scope="project",
        skills=["aes-audit-agent-project"],
        target_root=target,
        canonical_root=harness["canonical_root"],
    )
    approval = service.approve(plan.plan_id, reason="fixture")
    first = service.install(
        host="gemini-cli",
        scope="project",
        approved=True,
        target_root=target,
        canonical_root=harness["canonical_root"],
        plan_id=plan.plan_id,
    )
    assert first["installed"] is True
    first_id = first["integration_id"]
    upgraded = service.upgrade(host="gemini-cli", scope="project")
    assert upgraded["upgraded"] is True
    # History preserved: upgrade record references the old integration.
    with harness["handle"].session_factory() as session:
        from aes_adapters.storage.models import IntegrationUpgradeModel
        from sqlalchemy import select

        rows = session.execute(select(IntegrationUpgradeModel)).scalars().all()
        assert any(row.integration_id == first_id for row in rows)
    # Current integration replaced.
    current = service.status("gemini-cli")
    assert current["count"] == 2  # old lock preserved in history
    assert current["integrations"][0]["integration_id"] != first_id
    assert first_id in {item["integration_id"] for item in current["integrations"]}
    harness["handle"].close()


def test_mcp_only_and_cli_only_degrade_explicitly(tmp_path: Path) -> None:
    harness = build_mcp_harness(tmp_path, build_skills=True)
    service = harness["integration"]
    target = tmp_path / "project"
    target.mkdir()
    for host in ("mcp-only", "cli-only"):
        plan = service.plan(
            host=host,
            scope="project",
            skills=["aes-audit-agent-project"],
            target_root=target,
            canonical_root=harness["canonical_root"],
        )
        assert plan.unsupported_capabilities
    harness["handle"].close()
