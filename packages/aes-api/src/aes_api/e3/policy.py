"""S13 E3 generic policy engine (independent of any host/provider)."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

_DEFAULT_FORBIDDEN_COMMAND_TOKENS = (
    "git commit",
    "git push",
    "rm -rf /",
    "taskkill",
)


@dataclass
class ExecutionPolicy:
    working_directory: str = ""
    allowed_files: list[str] = field(default_factory=list)
    forbidden_files: list[str] = field(default_factory=list)
    allowed_commands: list[str] = field(default_factory=list)
    forbidden_commands: list[str] = field(default_factory=list)
    allow_git_commit: bool = False
    allow_git_push: bool = False
    allow_global_config_change: bool = False
    allow_network: bool = False
    model_request_budget: int = 20
    allow_paid_overage: bool = False

    def to_dict(self) -> dict[str, Any]:
        return {
            "working_directory": self.working_directory,
            "allowed_files": self.allowed_files,
            "forbidden_files": self.forbidden_files,
            "allowed_commands": self.allowed_commands,
            "forbidden_commands": self.forbidden_commands,
            "allow_git_commit": self.allow_git_commit,
            "allow_git_push": self.allow_git_push,
            "allow_global_config_change": self.allow_global_config_change,
            "allow_network": self.allow_network,
            "model_request_budget": self.model_request_budget,
            "allow_paid_overage": self.allow_paid_overage,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "ExecutionPolicy":
        return cls(
            working_directory=str(data.get("working_directory", "")),
            allowed_files=list(data.get("allowed_files", [])),
            forbidden_files=list(data.get("forbidden_files", [])),
            allowed_commands=list(data.get("allowed_commands", [])),
            forbidden_commands=list(data.get("forbidden_commands", [])),
            allow_git_commit=bool(data.get("allow_git_commit", False)),
            allow_git_push=bool(data.get("allow_git_push", False)),
            allow_global_config_change=bool(data.get("allow_global_config_change", False)),
            allow_network=bool(data.get("allow_network", False)),
            model_request_budget=int(data.get("model_request_budget", 20)),
            allow_paid_overage=bool(data.get("allow_paid_overage", False)),
        )


class PolicyViolation(Exception):
    def __init__(self, kind: str, detail: str) -> None:
        super().__init__(detail)
        self.kind = kind
        self.detail = detail


# Generic markers for "mutating global/user config" detection. Brand-specific
# config file names are supplied per-host (e.g. by the ClaudeCodeAgentHost
# constraints), not hardcoded in the generic policy.
DEFAULT_GLOBAL_CONFIG_MARKERS = ("settings.json", "settings.local.json", r"\.config", r"\.rc", "global")


class PolicyEngine:
    """Enforces an ExecutionPolicy independently of how the host runs."""

    def validate_plan(self, policy: ExecutionPolicy) -> list[str]:
        issues: list[str] = []
        from aes_api.e3.config import MAX_MODEL_REQUESTS

        if policy.model_request_budget > MAX_MODEL_REQUESTS:
            issues.append(f"模型请求预算不能超过 {MAX_MODEL_REQUESTS}")
        if not policy.allowed_files:
            issues.append("必须声明允许修改的文件")
        for cmd in policy.forbidden_commands:
            if cmd in _DEFAULT_FORBIDDEN_COMMAND_TOKENS or "commit" in cmd or "push" in cmd:
                if not policy.allow_git_commit and "commit" in cmd:
                    issues.append("禁止 git commit")
                if not policy.allow_git_push and "push" in cmd:
                    issues.append("禁止 git push")
        return issues

    def validate_command(self, command: str, policy: ExecutionPolicy) -> str | None:
        lowered = command.lower()
        for token in _DEFAULT_FORBIDDEN_COMMAND_TOKENS:
            if token in lowered and token not in policy.allowed_commands:
                # Explicit policy flags override the hard-coded defaults.
                if token == "git commit" and policy.allow_git_commit:
                    continue
                if token == "git push" and policy.allow_git_push:
                    continue
                return token
        if not policy.allow_git_commit and re.search(r"\bgit\s+commit\b", lowered):
            return "git commit"
        if not policy.allow_git_push and re.search(r"\bgit\s+push\b", lowered):
            return "git push"
        if not policy.allow_global_config_change:
            for marker in DEFAULT_GLOBAL_CONFIG_MARKERS:
                if re.search(marker, lowered):
                    return "global config mutation"
        return None

    def validate_evidence_command(self, command: str) -> str | None:
        """Validate a per-criterion evidence command (AES-controlled executor).

        Evidence commands are bound to acceptance criteria by AES, so only a
        small, side-effect-light set is allowed: the project's test entry point
        (python/pytest) and read-only docker compose validation. Shell operators
        and arbitrary programs are rejected.
        """
        import shlex

        try:
            argv = shlex.split(command or "")
        except ValueError:
            return "unparseable command"
        if not argv:
            return "empty command"
        for token in argv:
            if token in ("&&", "||", ";", "|", ">", ">>", "<", "`", "$("):
                return f"shell operator not allowed: {token}"
        head = argv[0]
        if head in ("python", "python3", "pytest"):
            return None
        if head == "docker":
            if argv[1:3] == ["compose", "config"]:
                return None
            return "only `docker compose config` is allowed"
        return f"evidence command not allowed: {head}"

    def check_file_scope(
        self,
        changed_rel: str,
        policy: ExecutionPolicy,
    ) -> str | None:
        # "**" = whole project tree allowed (new-project creation), except the
        # explicitly forbidden files (e.g. the .aes control directory).
        if "**" in policy.allowed_files:
            if any(
                changed_rel == forbidden
                or changed_rel.startswith(f"{forbidden}/")
                or (forbidden.endswith("/*") and changed_rel.startswith(forbidden[:-2] + "/"))
                for forbidden in policy.forbidden_files
            ):
                return "FILE_FORBIDDEN_CHANGED"
            return None
        if any(changed_rel == allowed or changed_rel.startswith(f"{allowed}/") for allowed in policy.allowed_files):
            return None
        if changed_rel in policy.forbidden_files:
            return "FILE_FORBIDDEN_CHANGED"
        return "FILE_OUT_OF_SCOPE"
