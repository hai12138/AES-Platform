"""Capability registry: tool-agnostic capability contracts."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from aes_workflows.model.enums import CapabilityId


@dataclass(frozen=True)
class Capability:
    capability_id: CapabilityId
    version: str
    description: str
    risk_level: str
    required_permissions: list[str]
    input_contract: str
    output_contract: str
    fallback_policy: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "capability_id": self.capability_id.value,
            "version": self.version,
            "description": self.description,
            "risk_level": self.risk_level,
            "required_permissions": self.required_permissions,
            "input_contract": self.input_contract,
            "output_contract": self.output_contract,
            "fallback_policy": self.fallback_policy,
        }


class CapabilityRegistry:
    def __init__(self) -> None:
        self._capabilities: dict[CapabilityId, Capability] = {
            CapabilityId.READ_FILES: Capability(
                CapabilityId.READ_FILES, "1.0.0", "Read project files",
                "LOW", ["read"], "paths", "content", "skip-with-review",
            ),
            CapabilityId.WRITE_FILES: Capability(
                CapabilityId.WRITE_FILES, "1.0.0", "Write project files",
                "HIGH", ["write"], "paths+content", "written-paths", "require-approval",
            ),
            CapabilityId.SEARCH_FILES: Capability(
                CapabilityId.SEARCH_FILES, "1.0.0", "Search project files",
                "LOW", ["read"], "query", "matches", "skip-with-review",
            ),
            CapabilityId.RUN_SAFE_COMMAND: Capability(
                CapabilityId.RUN_SAFE_COMMAND, "1.0.0", "Run approved safe commands",
                "HIGH", ["execute"], "argv", "exit+stdout", "block",
            ),
            CapabilityId.RUN_TESTS: Capability(
                CapabilityId.RUN_TESTS, "1.0.0", "Run project tests",
                "HIGH", ["execute"], "test-selector", "results", "block",
            ),
            CapabilityId.GIT_READ: Capability(
                CapabilityId.GIT_READ, "1.0.0", "Read git history/status",
                "LOW", ["read"], "repo-path", "git-info", "skip",
            ),
            CapabilityId.GIT_WRITE: Capability(
                CapabilityId.GIT_WRITE, "1.0.0", "Create branches/commits",
                "HIGH", ["write"], "commit-plan", "refs", "require-approval",
            ),
            CapabilityId.USER_APPROVAL: Capability(
                CapabilityId.USER_APPROVAL, "1.0.0", "Request explicit user approval",
                "LOW", ["user"], "approval-request", "decision", "block",
            ),
            CapabilityId.AES_CLI: Capability(
                CapabilityId.AES_CLI, "1.0.0", "Invoke the AES CLI",
                "MEDIUM", ["execute"], "argv", "structured-result", "block",
            ),
            CapabilityId.AES_KNOWLEDGE_QUERY: Capability(
                CapabilityId.AES_KNOWLEDGE_QUERY, "1.0.0", "Query AES knowledge",
                "LOW", ["read"], "query", "atoms+citations", "skip-with-review",
            ),
            CapabilityId.AES_STANDARD_QUERY: Capability(
                CapabilityId.AES_STANDARD_QUERY, "1.0.0", "Query AES standards",
                "LOW", ["read"], "rule-ids", "rules", "skip-with-review",
            ),
            CapabilityId.AES_PROJECT_INSPECT: Capability(
                CapabilityId.AES_PROJECT_INSPECT, "1.0.0", "Run project inspection",
                "MEDIUM", ["execute"], "project-path", "inventory", "block",
            ),
            CapabilityId.AES_STATIC_VALIDATE: Capability(
                CapabilityId.AES_STATIC_VALIDATE, "1.0.0", "Run static validation",
                "MEDIUM", ["execute"], "project-path", "findings", "block",
            ),
            CapabilityId.AES_RUNTIME_EVALUATE: Capability(
                CapabilityId.AES_RUNTIME_EVALUATE, "1.0.0", "Run runtime evaluation",
                "HIGH", ["execute"], "dataset+approval", "evaluation-run", "require-approval",
            ),
            CapabilityId.AES_ASSURANCE_REPORT: Capability(
                CapabilityId.AES_ASSURANCE_REPORT, "1.0.0", "Generate assurance report",
                "LOW", ["read"], "audit+eval ids", "report", "skip",
            ),
            CapabilityId.STRUCTURED_OUTPUT: Capability(
                CapabilityId.STRUCTURED_OUTPUT, "1.0.0", "Emit structured output",
                "LOW", ["none"], "schema", "json", "skip",
            ),
            CapabilityId.PARALLEL_EXECUTION: Capability(
                CapabilityId.PARALLEL_EXECUTION, "1.0.0", "Execute steps in parallel",
                "MEDIUM", ["execute"], "groups", "results", "serial-fallback",
            ),
            CapabilityId.ISOLATED_WORKTREE: Capability(
                CapabilityId.ISOLATED_WORKTREE, "1.0.0", "Work in an isolated worktree",
                "HIGH", ["write"], "base-ref", "worktree", "require-approval",
            ),
            CapabilityId.CONTEXT_LOADING: Capability(
                CapabilityId.CONTEXT_LOADING, "1.0.0", "Load bounded context",
                "LOW", ["read"], "references", "context", "skip",
            ),
        }

    def get(self, capability_id: str) -> Capability | None:
        try:
            return self._capabilities[CapabilityId(capability_id)]
        except (KeyError, ValueError):
            return None

    def known(self) -> set[str]:
        return {capability.value for capability in self._capabilities}

    def all(self) -> list[Capability]:
        return list(self._capabilities.values())
