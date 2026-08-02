"""Host product and surface detection (S11 §14, §29)."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path
from typing import Any

from aes_adapters.model import CapabilitySnapshot, HostProduct, HostSurface


HOST_PRODUCTS: dict[str, HostProduct] = {
    "claude-code": HostProduct(
        "claude-code",
        "Claude Code",
        ["cli", "ide", "desktop"],
        ">=1.0.0",
    ),
    "codex": HostProduct(
        "codex",
        "Codex",
        ["cli", "ide", "desktop"],
        ">=0.1.0",
    ),
    "github-copilot": HostProduct(
        "github-copilot",
        "GitHub Copilot",
        ["cli", "ide-agent", "cloud-agent", "code-review", "app", "sdk"],
        ">=1.0.0",
    ),
    "cursor": HostProduct(
        "cursor",
        "Cursor",
        ["ide", "cli"],
        ">=0.40.0",
    ),
    "gemini-cli": HostProduct(
        "gemini-cli",
        "Gemini CLI",
        ["cli", "headless"],
        ">=1.0.0",
    ),
    "generic-agent-skills": HostProduct(
        "generic-agent-skills",
        "Generic Agent Skills (open format)",
        ["cli", "agent"],
        ">=0.0.0",
    ),
    "agents-md": HostProduct(
        "agents-md",
        "AGENTS.md convention",
        ["repo", "nested"],
        ">=0.0.0",
    ),
    "mcp-only": HostProduct(
        "mcp-only",
        "MCP-only host",
        ["mcp"],
        ">=0.0.0",
    ),
    "cli-only": HostProduct(
        "cli-only",
        "CLI-only host",
        ["cli"],
        ">=0.0.0",
    ),
}


SURFACE_CAPABILITIES: dict[str, dict[str, str]] = {
    "claude-code/cli": {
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
    "codex/cli": {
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
    "github-copilot/cli": {
        "skills": "SUPPORTED",
        "skill_scripts": "SUPPORTED",
        "mcp_tools": "SUPPORTED",
        "mcp_resources": "UNSUPPORTED",
        "mcp_prompts": "UNSUPPORTED",
        "mcp_stdio": "SUPPORTED",
        "project_instructions": "SUPPORTED",
        "approval": "SUPPORTED",
        "headless_eval": "SUPPORTED",
    },
    "github-copilot/ide-agent": {
        "skills": "SUPPORTED",
        "skill_scripts": "VERSION_DEPENDENT",
        "mcp_tools": "SUPPORTED",
        "mcp_resources": "UNSUPPORTED",
        "mcp_prompts": "UNSUPPORTED",
        "mcp_http": "SUPPORTED",
        "project_instructions": "SUPPORTED",
        "approval": "VERSION_DEPENDENT",
        "headless_eval": "UNSUPPORTED",
    },
    "github-copilot/cloud-agent": {
        "skills": "SUPPORTED",
        "skill_scripts": "UNSUPPORTED",
        "mcp_tools": "SUPPORTED",
        "mcp_resources": "UNSUPPORTED",
        "mcp_prompts": "UNSUPPORTED",
        "project_instructions": "SUPPORTED",
        "approval": "SUPPORTED",
        "headless_eval": "UNSUPPORTED",
    },
    "github-copilot/code-review": {
        "skills": "UNSUPPORTED",
        "mcp_tools": "UNSUPPORTED",
        "project_instructions": "SUPPORTED",
        "approval": "UNKNOWN",
        "headless_eval": "UNSUPPORTED",
    },
    "cursor/ide": {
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
    "cursor/cli": {
        "skills": "SUPPORTED",
        "mcp_tools": "SUPPORTED",
        "project_instructions": "SUPPORTED",
        "headless_eval": "SUPPORTED",
    },
    "gemini-cli/cli": {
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
    "generic-agent-skills/cli": {
        "skills": "SUPPORTED",
        "skill_scripts": "VERSION_DEPENDENT",
        "mcp_tools": "UNKNOWN",
        "mcp_resources": "UNKNOWN",
        "mcp_prompts": "UNKNOWN",
        "project_instructions": "UNKNOWN",
        "headless_eval": "UNKNOWN",
    },
    "agents-md/repo": {
        "project_instructions": "SUPPORTED",
        "skills": "UNKNOWN",
        "mcp_tools": "UNKNOWN",
        "headless_eval": "UNKNOWN",
    },
    "mcp-only/mcp": {
        "mcp_tools": "SUPPORTED",
        "mcp_resources": "VERSION_DEPENDENT",
        "mcp_prompts": "VERSION_DEPENDENT",
        "skills": "UNSUPPORTED",
        "project_instructions": "PARTIALLY_SUPPORTED",
        "headless_eval": "UNKNOWN",
    },
    "cli-only/cli": {
        "skills": "UNSUPPORTED",
        "mcp_tools": "UNSUPPORTED",
        "project_instructions": "UNSUPPORTED",
        "headless_eval": "UNKNOWN",
    },
}


VERSION_COMMANDS: dict[str, list[str]] = {
    "claude-code": ["claude", "--version"],
    "codex": ["codex", "--version"],
    "github-copilot": ["gh", "copilot", "--version"],
    "cursor": ["cursor", "--version"],
    "gemini-cli": ["gemini", "--version"],
}


class HostDetector:
    """Detect hosts from a static registry, optionally probing the machine."""

    def __init__(self, *, allow_real: bool = False) -> None:
        self.allow_real = allow_real

    def detect(self, host: str = "") -> dict[str, Any]:
        if host and host not in HOST_PRODUCTS:
            return {
                "host": host,
                "status": "UNKNOWN_HOST",
                "surfaces": [],
                "diagnostics": [f"unknown host product {host!r}"],
            }
        targets = [host] if host else list(HOST_PRODUCTS)
        snapshots: list[CapabilitySnapshot] = []
        for host_id in targets:
            product = HOST_PRODUCTS[host_id]
            for surface_id in product.surfaces:
                key = f"{host_id}/{surface_id}"
                capabilities = dict(SURFACE_CAPABILITIES.get(key, {}))
                version, method, diagnostics = self._probe(host_id, surface_id)
                snapshots.append(
                    CapabilitySnapshot(
                        host_id=host_id,
                        surface_id=surface_id,
                        detected_version=version,
                        detection_method=method,
                        capabilities=capabilities,
                        configuration_locations=self._config_locations(host_id, surface_id),
                        confidence="HIGH" if method == "REAL_PROBE" else "LOW",
                        diagnostics=diagnostics,
                    )
                )
        return {
            "detection_runs": [s.to_dict() for s in snapshots],
            "allow_real_probe": self.allow_real,
            "note": "static registry capability; real host verification is opt-in",
        }

    def _probe(self, host_id: str, surface_id: str) -> tuple[str, str, list[str]]:
        if not self.allow_real:
            return "", "STATIC_REGISTRY", ["real probing disabled"]
        command = VERSION_COMMANDS.get(host_id)
        if command is None or shutil.which(command[0]) is None:
            return "", "STATIC_REGISTRY", [f"{command[0] if command else host_id} not installed"]
        try:
            result = subprocess.run(
                command,
                capture_output=True,
                text=True,
                timeout=10,
                check=False,
            )
            version = (result.stdout or result.stderr).strip().splitlines()
            return version[0] if version else "unknown", "REAL_PROBE", []
        except (OSError, subprocess.TimeoutExpired) as exc:
            return "", "STATIC_REGISTRY", [f"probe failed: {exc}"]

    @staticmethod
    def _config_locations(host_id: str, surface_id: str) -> list[str]:
        home = Path.home()
        locations: dict[str, list[str]] = {
            "claude-code": [".claude/settings.json", ".claude.json"],
            "codex": [".codex/config.toml", ".codex/skills"],
            "github-copilot": [".github/skills", ".github/copilot-instructions.md"],
            "cursor": [".cursor/rules", ".cursor/mcp.json"],
            "gemini-cli": [".gemini/settings.json", "GEMINI.md"],
            "generic-agent-skills": ["skills"],
            "agents-md": ["AGENTS.md"],
            "mcp-only": [".mcp.json"],
            "cli-only": [],
        }
        return [str(home / rel) for rel in locations.get(host_id, [])]

    def snapshot(self, host_id: str, surface_id: str = "") -> CapabilitySnapshot | None:
        result = self.detect(host_id)
        for run in result["detection_runs"]:
            if run["host_id"] == host_id and (not surface_id or run["surface_id"] == surface_id):
                return CapabilitySnapshot(**run)
        return None
