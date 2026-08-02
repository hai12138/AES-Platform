"""Integration planning and conflict detection (S11 §26, §32)."""

from __future__ import annotations

import hashlib
import json
import uuid
from pathlib import Path
from typing import Any

from aes_adapters.adapters import ADAPTERS, SkillInfo, parse_skill_dir
from aes_adapters.config import (
    extract_managed_block,
    parseable,
    resolve_safe,
)
from aes_adapters.model import IntegrationPlan


def _new_id(prefix: str) -> str:
    return f"{prefix}-" + uuid.uuid4().hex[:12].upper()


def _content_hash(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


class IntegrationPlanner:
    """Build a concrete, reviewable integration plan for one host surface."""

    def __init__(self) -> None:
        self.adapters = ADAPTERS

    def plan(
        self,
        *,
        host: str,
        surface: str = "",
        scope: str = "project",
        adapter_id: str = "",
        target_root: str | Path,
        canonical_artifacts: list[Path],
        detected_version: str = "",
    ) -> IntegrationPlan:
        adapter = self.adapters.get(adapter_id or host)
        if adapter is None:
            raise ValueError(f"no adapter for host {host!r}")
        capability_mapping = adapter.capability_mapping()
        plan = IntegrationPlan(
            plan_id=_new_id("IPL"),
            host_installation=host,
            host_surface=surface or adapter.spec.supported_surfaces[0],
            scope=scope,
            detected_version=detected_version,
            adapter_id=adapter.spec.adapter_id,
            capability_mapping=capability_mapping,
            unsupported_capabilities=adapter.unsupported_capabilities(),
            risk_level="MEDIUM" if scope == "user" else "LOW",
        )
        root = Path(target_root).expanduser().resolve()
        skill_dirs: list[Path] = []
        for artifact in canonical_artifacts:
            candidate = Path(artifact)
            if (candidate / "SKILL.md").exists():
                skill_dirs.append(candidate)
            else:
                for skill_md in candidate.rglob("SKILL.md"):
                    skill_dirs.append(skill_md.parent)
        plan.skills = [
            {"name": parse_skill_dir(path).name, "source": str(path)}
            for path in skill_dirs
        ]
        self._build_files(plan, adapter, root, skill_dirs)
        self._detect_conflicts(plan, root)
        plan.verification_steps = self._verification_steps(plan)
        plan.rollback_steps = [
            "restore all backed-up configuration files",
            "remove files created by this plan",
            "remove AES managed blocks from instruction files",
        ]
        plan.security_effects = [
            "adds AES MCP server configuration" if plan.mcp_servers else "no MCP configuration",
            "adds managed instruction blocks" if plan.managed_blocks else "no instruction blocks",
            "does not enable hooks by default",
            "does not store secrets in configuration",
        ]
        return plan

    def _build_files(
        self,
        plan: IntegrationPlan,
        adapter: Any,
        root: Path,
        skill_dirs: list[Path],
    ) -> None:
        adapter_id = adapter.spec.adapter_id
        supports_skills = adapter.capability_mapping().get("skills") in (
            "SUPPORTED",
            "PARTIALLY_SUPPORTED",
        )
        if supports_skills:
            for skill_dir in skill_dirs:
                skill = parse_skill_dir(skill_dir)
                relative = self._skill_relative(adapter_id, skill.name)
                target = resolve_safe(root, relative)
                files = adapter.artifact_files(skill)
                for rel, content in files.items():
                    plan.files_to_create.append(
                        {
                            "path": str(target / rel),
                            "content": content,
                            "source": "host-artifact",
                            "kind": "create",
                        }
                    )
        # Instruction files (managed blocks) per adapter.
        instructions = self._instruction_targets(adapter_id)
        for rel, block_id, snippet in instructions:
            target = resolve_safe(root, rel)
            plan.files_to_modify.append(
                {
                    "path": str(target),
                    "managed_block_id": block_id,
                    "content": snippet,
                    "existing_hash": _content_hash(target.read_text(encoding="utf-8"))
                    if target.exists()
                    else "",
                }
            )
            plan.managed_blocks.append(
                {"path": str(target), "block_id": block_id}
            )
        # MCP configuration.
        mcp_target = resolve_safe(root, ".mcp.json")
        if adapter_id in ("claude-code", "codex", "cursor", "gemini-cli", "mcp-only"):
            plan.files_to_modify.append(
                {
                    "path": str(mcp_target),
                    "managed_block_id": "mcp-servers",
                    "kind": "structured",
                    "merge_key": ["mcpServers", "aes"],
                    "content": json.dumps(
                        {
                            "mcpServers": {
                                "aes": {
                                    "command": "aes",
                                    "args": ["mcp", "serve", "--transport", "stdio"],
                                    "env": {},
                                }
                            }
                        },
                        indent=2,
                    ),
                    "existing_hash": _content_hash(mcp_target.read_text(encoding="utf-8"))
                    if mcp_target.exists()
                    else "",
                }
            )
            plan.mcp_servers.append({"name": "aes", "transport": "stdio"})

    def _skill_relative(self, adapter_id: str, skill_name: str) -> str:
        mapping = {
            "claude-code": f".claude/skills/{skill_name}",
            "codex": f".codex/skills/{skill_name}",
            "github-copilot": f".github/skills/{skill_name}",
            "cursor": f".cursor/skills/{skill_name}",
            "gemini-cli": f".gemini/skills/{skill_name}",
            "generic-agent-skills": f"skills/{skill_name}",
            "agents-md": "AGENTS.md",
            "mcp-only": "aes-mcp",
            "cli-only": "aes-cli",
        }
        return mapping.get(adapter_id, f"skills/{skill_name}")

    def _instruction_targets(self, adapter_id: str) -> list[tuple[str, str, str]]:
        targets = {
            "claude-code": [("CLAUDE.md", "claude-code", "Use the AES CLI for deterministic checks and the AES MCP server for standards, knowledge, audits and evaluations. Do not modify project code outside the workflow.")],
            "codex": [("AGENTS.md", "codex", "Use the AES CLI and AES MCP server for deterministic checks. AES skills are available under .codex/skills.")],
            "github-copilot": [("AGENTS.md", "github-copilot", "Use AES MCP tools for standards, knowledge, audits and evaluations. Skills are available per surface.")],
            "cursor": [("AGENTS.md", "cursor", "Use the AES CLI and AES MCP server. Cursor rules under .cursor/rules carry the usage gates.")],
            "gemini-cli": [("GEMINI.md", "gemini-cli", "Use the AES CLI and AES MCP server. Skills are available under .gemini/skills.")],
            "agents-md": [("AGENTS.md", "agents-md", "Use the AES CLI for deterministic checks. AES managed content is inside the managed block.")],
            "mcp-only": [("AES_MCP_GUIDE.md", "mcp-only", "This host uses AES MCP tools directly. Skill trigger automation is not available; explicit tool invocation is required.")],
            "cli-only": [("AES_CLI_GUIDE.md", "cli-only", "This host uses the AES CLI. Run the commands in the guide and record manual completion gates.")],
        }
        return targets.get(adapter_id, [])

    def _detect_conflicts(self, plan: IntegrationPlan, root: Path) -> None:
        for file_entry in plan.files_to_create:
            path = Path(file_entry["path"])
            if path.exists():
                plan.conflicts.append(
                    {
                        "type": "EXISTING_FILE",
                        "path": str(path),
                        "resolution": "USER_DECISION",
                        "message": "file already exists; AES will not overwrite it",
                    }
                )
        for block in plan.managed_blocks:
            path = Path(block["path"])
            if path.exists():
                existing, _ = extract_managed_block(path.read_text(encoding="utf-8"), block["block_id"])
                if existing is not None:
                    plan.conflicts.append(
                        {
                            "type": "MANAGED_BLOCK_EXISTS",
                            "path": str(path),
                            "block_id": block["block_id"],
                            "resolution": "SAFE_MERGE",
                            "message": "AES managed block already present; safe merge applies",
                        }
                    )
        mcp_path = root / ".mcp.json"
        if mcp_path.exists() and parseable(mcp_path):
            try:
                data = json.loads(mcp_path.read_text(encoding="utf-8"))
                servers = data.get("mcpServers", {})
                if "aes" in servers:
                    plan.conflicts.append(
                        {
                            "type": "MCP_SERVER_EXISTS",
                            "path": str(mcp_path),
                            "resolution": "UPGRADE_REQUIRED",
                            "message": "an 'aes' MCP server entry already exists",
                        }
                    )
            except json.JSONDecodeError:
                plan.conflicts.append(
                    {
                        "type": "CORRUPT_CONFIG",
                        "path": str(mcp_path),
                        "resolution": "BLOCKED",
                        "message": ".mcp.json is not valid JSON; fix it manually before integration",
                    }
                )
        # Detect multiple AES integrations (integration markers).
        for marker in ("AGENTS.md", "CLAUDE.md", "GEMINI.md"):
            path = root / marker
            if path.exists():
                text = path.read_text(encoding="utf-8")
                count = text.count("AES-MANAGED-BEGIN")
                if count > 1:
                    plan.conflicts.append(
                        {
                            "type": "MULTI_VERSION_INTEGRATION",
                            "path": str(path),
                            "resolution": "REVIEW_REQUIRED",
                            "message": f"{count} AES managed blocks found in {marker}",
                        }
                    )

    def _verification_steps(self, plan: IntegrationPlan) -> list[str]:
        steps = ["FILES_PRESENT", "CONFIG_PARSEABLE", "MANAGED_BLOCK_VALID"]
        if plan.mcp_servers:
            steps += [
                "MCP_CONFIG_DISCOVERED",
                "MCP_SERVER_STARTS",
                "MCP_PROTOCOL_NEGOTIATED",
                "TOOLS_LISTED",
                "RESOURCES_LISTED",
                "PROMPTS_LISTED",
                "READ_ONLY_TOOL_WORKS",
                "STATE_CHANGE_TOOL_BLOCKED",
            ]
        if plan.skills:
            steps += ["SKILL_DISCOVERED", "SKILL_EXPLICIT_INVOCATION", "SKILL_TRIGGER_FIXTURE"]
        steps += ["HOST_EXIT_STATUS"]
        return steps
