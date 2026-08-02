"""Nine formal host adapters and the host artifact compiler (S11 §15-§25)."""

from __future__ import annotations

import hashlib
import json
from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from aes_adapters.model import AdapterSpec, HostArtifact
from aes_adapters.version import ADAPTER_VERSION


def _utcnow() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class SkillInfo:
    skill_id: str
    name: str
    description: str
    body: str
    version: str = "0.1.0"


def parse_skill_dir(skill_dir: Path, *, skill_id: str = "") -> SkillInfo:
    skill_md = skill_dir / "SKILL.md"
    if not skill_md.exists():
        raise ValueError(f"missing SKILL.md in {skill_dir}")
    text = skill_md.read_text(encoding="utf-8")
    if not text.startswith("---"):
        raise ValueError(f"SKILL.md in {skill_dir} has no frontmatter")
    parts = text.split("---", 2)
    frontmatter = parts[1] if len(parts) >= 3 else ""
    body = parts[2] if len(parts) >= 3 else text
    name = ""
    description = ""
    for line in frontmatter.splitlines():
        if line.startswith("name:"):
            name = line.split(":", 1)[1].strip().strip("'\"")
        elif line.startswith("description:"):
            description = line.split(":", 1)[1].strip().strip("'\"")
    if not name:
        name = skill_dir.name
    return SkillInfo(
        skill_id=skill_id or name,
        name=name,
        description=description,
        body=body.strip(),
    )


def render_skill_md(skill: SkillInfo) -> str:
    return (
        f"---\nname: {skill.name}\ndescription: {skill.description}\n---\n\n"
        f"{skill.body}\n"
    )


class Adapter(ABC):
    """Unified adapter contract. Adapters only derive artifacts; they never
    modify canonical skills."""

    spec: AdapterSpec

    @abstractmethod
    def artifact_files(self, skill: SkillInfo) -> dict[str, str]:
        """Return relative path -> content for the host artifact."""

    def capability_mapping(self) -> dict[str, str]:
        return dict(self.spec.capabilities)

    def unsupported_capabilities(self) -> list[str]:
        return [
            capability
            for capability, status in self.capability_mapping().items()
            if status in ("UNSUPPORTED", "UNKNOWN")
        ]

    def compile(
        self,
        *,
        skill: SkillInfo,
        skill_dir: Path,
        target_dir: Path,
        canonical_skill_release: str,
        canonical_hashes: dict[str, str],
        host_version: str = "",
    ) -> HostArtifact:
        files = self.artifact_files(skill)
        sorted_paths = sorted(files)
        digest = hashlib.sha256()
        for rel in sorted_paths:
            digest.update(rel.encode("utf-8"))
            digest.update(b"\x00")
            digest.update(files[rel].encode("utf-8"))
            digest.update(b"\x00")
        artifact_hash = digest.hexdigest()
        artifact_id = f"HA-{artifact_hash[:16].upper()}"
        target = target_dir / self.spec.adapter_id / skill.name
        target.mkdir(parents=True, exist_ok=True)
        written: list[str] = []
        for rel in sorted_paths:
            path = target / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(files[rel], encoding="utf-8")
            written.append(rel)
        return HostArtifact(
            host_artifact_id=artifact_id,
            adapter_id=self.spec.adapter_id,
            adapter_version=self.spec.version,
            host_product=self.spec.host_product,
            host_surface=self.spec.supported_surfaces[0] if self.spec.supported_surfaces else "",
            host_version=host_version,
            canonical_skill_release=canonical_skill_release,
            canonical_skill_hashes=canonical_hashes,
            generated_files=written,
            mcp_configuration=self._mcp_configuration(skill),
            instruction_configuration=self._instruction_configuration(skill),
            hooks=[],
            subagents=[],
            plugins=self._plugins(skill),
            extensions=self._extensions(skill),
            capability_mapping=self.capability_mapping(),
            unsupported_capabilities=self.unsupported_capabilities(),
            security_policy={
                "shell": False,
                "network": False,
                "secret": False,
                "user_config_overwrite": False,
                "managed_blocks_only": True,
            },
            artifact_hash=artifact_hash,
            created_at=_utcnow(),
        )

    def _mcp_configuration(self, skill: SkillInfo) -> dict[str, Any]:
        return {}

    def _instruction_configuration(self, skill: SkillInfo) -> dict[str, Any]:
        return {}

    def _plugins(self, skill: SkillInfo) -> list[dict[str, Any]]:
        return []

    def _extensions(self, skill: SkillInfo) -> list[dict[str, Any]]:
        return []


class ClaudeCodeAdapter(Adapter):
    spec = AdapterSpec(
        adapter_id="claude-code",
        version=ADAPTER_VERSION,
        host_product="claude-code",
        supported_surfaces=["cli", "ide", "desktop"],
        supported_version_range=">=1.0.0",
        capabilities={
            "skills": "SUPPORTED",
            "skill_scripts": "SUPPORTED",
            "mcp_tools": "SUPPORTED",
            "mcp_resources": "SUPPORTED",
            "mcp_prompts": "SUPPORTED",
            "mcp_stdio": "SUPPORTED",
            "mcp_http": "VERSION_DEPENDENT",
            "project_instructions": "SUPPORTED",
            "hooks": "VERSION_DEPENDENT",
            "subagents": "VERSION_DEPENDENT",
            "plugins": "SUPPORTED",
            "approval": "SUPPORTED",
            "sandbox": "VERSION_DEPENDENT",
            "headless_eval": "SUPPORTED",
        },
    )

    def artifact_files(self, skill: SkillInfo) -> dict[str, str]:
        return {
            "SKILL.md": render_skill_md(skill),
            "plugin.json": json.dumps(
                {
                    "name": "aes-lab",
                    "description": "AES Lab integration plugin",
                    "version": "0.1.0",
                    "skills": [skill.name],
                },
                indent=2,
            ),
        }


class CodexAdapter(Adapter):
    spec = AdapterSpec(
        adapter_id="codex",
        version=ADAPTER_VERSION,
        host_product="codex",
        supported_surfaces=["cli", "ide", "desktop"],
        supported_version_range=">=0.1.0",
        capabilities={
            "skills": "SUPPORTED",
            "skill_scripts": "SUPPORTED",
            "mcp_tools": "SUPPORTED",
            "mcp_resources": "SUPPORTED",
            "mcp_prompts": "SUPPORTED",
            "mcp_stdio": "SUPPORTED",
            "mcp_http": "VERSION_DEPENDENT",
            "project_instructions": "SUPPORTED",
            "hooks": "VERSION_DEPENDENT",
            "subagents": "VERSION_DEPENDENT",
            "plugins": "SUPPORTED",
            "approval": "SUPPORTED",
            "sandbox": "SUPPORTED",
            "headless_eval": "SUPPORTED",
        },
    )

    def artifact_files(self, skill: SkillInfo) -> dict[str, str]:
        return {
            "SKILL.md": render_skill_md(skill),
            "codex-plugin.json": json.dumps(
                {
                    "name": "aes-lab",
                    "version": "0.1.0",
                    "skill": skill.name,
                    "managed": True,
                },
                indent=2,
            ),
        }


class GitHubCopilotAdapter(Adapter):
    spec = AdapterSpec(
        adapter_id="github-copilot",
        version=ADAPTER_VERSION,
        host_product="github-copilot",
        supported_surfaces=["cli", "ide-agent", "cloud-agent", "code-review", "app", "sdk"],
        supported_version_range=">=1.0.0",
        capabilities={
            "skills": "SUPPORTED",
            "skill_scripts": "VERSION_DEPENDENT",
            "mcp_tools": "SUPPORTED",
            "mcp_resources": "UNSUPPORTED",
            "mcp_prompts": "UNSUPPORTED",
            "mcp_stdio": "SUPPORTED",
            "project_instructions": "SUPPORTED",
            "approval": "SUPPORTED",
            "headless_eval": "UNSUPPORTED",
        },
    )

    def artifact_files(self, skill: SkillInfo) -> dict[str, str]:
        # Copilot surfaces are intentionally merged here only at the artifact
        # level; capability resolution stays per-surface in the detector.
        return {
            "SKILL.md": render_skill_md(skill),
            "copilot-instructions.md": (
                f"# AES Lab managed block\n"
                f"Use the {skill.name} skill for {skill.description}\n"
            ),
        }


class CursorAdapter(Adapter):
    spec = AdapterSpec(
        adapter_id="cursor",
        version=ADAPTER_VERSION,
        host_product="cursor",
        supported_surfaces=["ide", "cli"],
        supported_version_range=">=0.40.0",
        capabilities={
            "skills": "SUPPORTED",
            "skill_scripts": "SUPPORTED",
            "mcp_tools": "SUPPORTED",
            "mcp_resources": "SUPPORTED",
            "mcp_prompts": "SUPPORTED",
            "mcp_http": "SUPPORTED",
            "project_instructions": "SUPPORTED",
            "rules": "SUPPORTED",
            "hooks": "VERSION_DEPENDENT",
            "subagents": "VERSION_DEPENDENT",
            "approval": "SUPPORTED",
            "headless_eval": "UNSUPPORTED",
        },
    )

    def artifact_files(self, skill: SkillInfo) -> dict[str, str]:
        return {
            "SKILL.md": render_skill_md(skill),
            "rules/aes-usage.mdc": (
                f"---\ndescription: AES Lab usage rules\n---\n\n"
                f"Use `aes` CLI for deterministic checks. Skill: {skill.name}\n"
            ),
        }


class GeminiCliAdapter(Adapter):
    spec = AdapterSpec(
        adapter_id="gemini-cli",
        version=ADAPTER_VERSION,
        host_product="gemini-cli",
        supported_surfaces=["cli", "headless"],
        supported_version_range=">=1.0.0",
        capabilities={
            "skills": "SUPPORTED",
            "skill_scripts": "SUPPORTED",
            "mcp_tools": "SUPPORTED",
            "mcp_resources": "SUPPORTED",
            "mcp_prompts": "SUPPORTED",
            "mcp_stdio": "SUPPORTED",
            "project_instructions": "SUPPORTED",
            "hooks": "VERSION_DEPENDENT",
            "subagents": "EXPERIMENTAL",
            "sandbox": "SUPPORTED",
            "headless_eval": "SUPPORTED",
        },
    )

    def artifact_files(self, skill: SkillInfo) -> dict[str, str]:
        return {
            "SKILL.md": render_skill_md(skill),
            "gemini-extension.json": json.dumps(
                {
                    "name": "aes-lab",
                    "version": "0.1.0",
                    "skills": [skill.name],
                    "managed": True,
                },
                indent=2,
            ),
        }


class GenericAgentSkillsAdapter(Adapter):
    spec = AdapterSpec(
        adapter_id="generic-agent-skills",
        version=ADAPTER_VERSION,
        host_product="generic-agent-skills",
        supported_surfaces=["cli", "agent"],
        supported_version_range=">=0.0.0",
        capabilities={
            "skills": "SUPPORTED",
            "skill_scripts": "VERSION_DEPENDENT",
            "mcp_tools": "UNKNOWN",
            "mcp_resources": "UNKNOWN",
            "mcp_prompts": "UNKNOWN",
            "project_instructions": "UNKNOWN",
            "headless_eval": "UNKNOWN",
        },
    )

    def artifact_files(self, skill: SkillInfo) -> dict[str, str]:
        return {
            "SKILL.md": render_skill_md(skill),
            "INTEGRATION.md": (
                "# Generic Agent Skills integration\n\n"
                "Capability gaps:\n- MCP: UNKNOWN\n- Hooks: UNKNOWN\n"
                "- Approval: UNKNOWN\n- Sandbox: UNKNOWN\n\n"
                "Manual verification steps:\n1. Copy the skill directory into the "
                "host skill discovery path.\n2. Invoke the skill explicitly.\n"
                "3. Confirm the completion gates pass.\n"
                "Status: PARTIALLY_SUPPORTED until host verification proves otherwise.\n"
            ),
        }


class AgentsMdAdapter(Adapter):
    spec = AdapterSpec(
        adapter_id="agents-md",
        version=ADAPTER_VERSION,
        host_product="agents-md",
        supported_surfaces=["repo", "nested"],
        supported_version_range=">=0.0.0",
        capabilities={
            "project_instructions": "SUPPORTED",
            "skills": "UNKNOWN",
            "mcp_tools": "UNKNOWN",
            "headless_eval": "UNKNOWN",
        },
    )

    def artifact_files(self, skill: SkillInfo) -> dict[str, str]:
        return {
            "AGENTS.md.managed-block": (
                f"<!-- AES-MANAGED-BEGIN:agents-md -->\n"
                f"# AES Lab\n"
                f"Use the AES CLI for deterministic checks. Skill: {skill.name} - "
                f"{skill.description}\n"
                f"<!-- AES-MANAGED-END:agents-md -->\n"
            ),
        }


class McpOnlyAdapter(Adapter):
    spec = AdapterSpec(
        adapter_id="mcp-only",
        version=ADAPTER_VERSION,
        host_product="mcp-only",
        supported_surfaces=["mcp"],
        supported_version_range=">=0.0.0",
        capabilities={
            "mcp_tools": "SUPPORTED",
            "mcp_resources": "VERSION_DEPENDENT",
            "mcp_prompts": "VERSION_DEPENDENT",
            "skills": "UNSUPPORTED",
            "project_instructions": "PARTIALLY_SUPPORTED",
            "headless_eval": "UNKNOWN",
        },
    )

    def artifact_files(self, skill: SkillInfo) -> dict[str, str]:
        return {
            "MCP_GUIDE.md": (
                f"# AES MCP-only guide for {skill.name}\n\n"
                "This host supports MCP tools but not skills. Use the AES MCP "
                "tools directly. Missing skill trigger automation is a risk: "
                "explicit tool invocation is required.\n"
            ),
        }


class CliOnlyAdapter(Adapter):
    spec = AdapterSpec(
        adapter_id="cli-only",
        version=ADAPTER_VERSION,
        host_product="cli-only",
        supported_surfaces=["cli"],
        supported_version_range=">=0.0.0",
        capabilities={
            "skills": "UNSUPPORTED",
            "mcp_tools": "UNSUPPORTED",
            "project_instructions": "UNSUPPORTED",
            "headless_eval": "UNKNOWN",
        },
    )

    def artifact_files(self, skill: SkillInfo) -> dict[str, str]:
        return {
            "CLI_GUIDE.md": (
                f"# AES CLI-only guide for {skill.name}\n\n"
                "Commands:\n- `aes workflow list`\n- `aes skills validate`\n"
                "Manual completion gates:\n1. Run the AES static validation.\n"
                "2. Record the audit result.\nStatus: degraded; no automatic "
                "integration is claimed.\n"
            ),
        }


ADAPTERS: dict[str, Adapter] = {
    adapter.spec.adapter_id: adapter
    for adapter in (
        ClaudeCodeAdapter(),
        CodexAdapter(),
        GitHubCopilotAdapter(),
        CursorAdapter(),
        GeminiCliAdapter(),
        GenericAgentSkillsAdapter(),
        AgentsMdAdapter(),
        McpOnlyAdapter(),
        CliOnlyAdapter(),
    )
}


class HostArtifactCompiler:
    """Compile canonical skills into deterministic host artifacts."""

    def __init__(self, *, output_root: str | Path) -> None:
        self.output_root = Path(output_root)

    def compile_skill(
        self,
        *,
        adapter_id: str,
        skill_dir: str | Path,
        canonical_skill_release: str,
        canonical_hashes: dict[str, str] | None = None,
        host_version: str = "",
    ) -> HostArtifact:
        adapter = ADAPTERS.get(adapter_id)
        if adapter is None:
            raise ValueError(f"unknown adapter {adapter_id!r}")
        skill = parse_skill_dir(Path(skill_dir))
        return adapter.compile(
            skill=skill,
            skill_dir=Path(skill_dir),
            target_dir=self.output_root,
            canonical_skill_release=canonical_skill_release,
            canonical_hashes=canonical_hashes or {},
            host_version=host_version,
        )

    def compile_all(
        self,
        *,
        adapter_id: str,
        skill_dirs: list[Path],
        canonical_skill_release: str,
    ) -> list[HostArtifact]:
        return [
            self.compile_skill(
                adapter_id=adapter_id,
                skill_dir=skill_dir,
                canonical_skill_release=canonical_skill_release,
            )
            for skill_dir in skill_dirs
        ]
