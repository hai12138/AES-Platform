"""Shared S11 fixtures: MCP server, integration service and host artifacts."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from aes_adapters.adapters import ADAPTERS, HostArtifactCompiler
from aes_adapters.service import IntegrationService
from aes_adapters.storage.repository import HostAdapterRepository
from aes_mcp.server import MCPServer
from aes_mcp.services import default_services
from tests.fixtures.skills_helpers import (
    REPO_ROOT,
    SKILL_ROOT,
    WORKFLOW_ROOT,
    build_all_skills,
    build_skills_harness,
)


def build_mcp_harness(
    tmp_path: Path,
    *,
    home: Path | None = None,
    build_skills: bool = False,
) -> dict[str, Any]:
    """Full S11 harness: standards + workflows + skills + MCP + integrations."""
    skills_harness = build_skills_harness(tmp_path, home=home)
    handle = skills_harness["handle"]
    state_root = tmp_path / "integrations"
    integration = IntegrationService(
        HostAdapterRepository(handle),
        state_root=state_root,
    )
    services = default_services(
        handle,
        skills_root=SKILL_ROOT,
        workflows_root=WORKFLOW_ROOT,
        output_root=tmp_path / "mcp-out",
        integration_backend=integration,
    )
    services.register_workflows_and_skills()
    server = MCPServer(
        services,
        allowed_roots=[tmp_path],
        host="fixture",
        adapter="fixture",
    )
    builds = build_all_skills(skills_harness) if build_skills else {}
    return {
        **skills_harness,
        "services": services,
        "server": server,
        "integration": integration,
        "state_root": state_root,
        "canonical_root": skills_harness["skill_service"].output_root,
        "builds": builds,
        "repo_root": REPO_ROOT,
        "skills_root": SKILL_ROOT,
        "workflows_root": WORKFLOW_ROOT,
    }


def build_host_artifacts(
    harness: dict[str, Any],
    *,
    adapters: list[str] | None = None,
) -> dict[str, dict[str, str]]:
    """Compile every built canonical skill through each adapter.

    Returns {adapter_id: {skill_name: artifact_hash}}.
    """
    canonical_root = Path(harness["canonical_root"])
    skill_dirs = sorted(skill_md.parent for skill_md in canonical_root.rglob("SKILL.md"))
    result: dict[str, dict[str, str]] = {}
    for adapter_id in (adapters or list(ADAPTERS)):
        output = harness["state_root"] / "artifacts-fixture"
        compiler = HostArtifactCompiler(output_root=output)
        result[adapter_id] = {}
        for skill_dir in skill_dirs:
            artifact = compiler.compile_skill(
                adapter_id=adapter_id,
                skill_dir=skill_dir,
                canonical_skill_release="S10-RELEASE",
            )
            result[adapter_id][skill_dir.name] = artifact.artifact_hash
    return result
