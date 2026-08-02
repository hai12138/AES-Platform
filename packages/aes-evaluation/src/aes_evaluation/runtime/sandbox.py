"""Sandbox capability policy: modes, defaults and Windows capability notes."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from aes_evaluation.errors import environment_blocked
from aes_evaluation.model.enums import ExecutionMode


@dataclass(frozen=True)
class SandboxPolicy:
    execution_mode: ExecutionMode = ExecutionMode.NO_EXECUTION
    network: str = "blocked"
    filesystem: str = "workspace-only"
    env_whitelist: list[str] = field(default_factory=lambda: ["PATH", "SYSTEMROOT", "TEMP", "TMP"])
    allowed_commands: list[str] = field(default_factory=list)
    max_cpu_percent: int = 100
    max_memory_mb: int = 1024
    max_disk_mb: int = 512
    max_processes: int = 8
    timeout_seconds: int = 60
    max_output_bytes: int = 1_000_000
    max_artifact_bytes: int = 10_000_000
    windows_isolation_limited: bool = True
    requires_container: bool = False

    def resolve(self, *, risk_level: str, project_known: bool) -> "SandboxPolicy":
        if not project_known:
            raise environment_blocked(
                "unknown project: execution requires explicit approval and a known fixture"
            )
        if self.execution_mode == ExecutionMode.NO_EXECUTION:
            raise environment_blocked("execution mode NO_EXECUTION")
        if self.execution_mode == ExecutionMode.CONTAINER and self.requires_container:
            raise environment_blocked(
                "container isolation required but unavailable; run blocked"
            )
        return self

    def env_for(self, extra: dict[str, str] | None = None) -> dict[str, str]:
        import os

        env: dict[str, str] = {}
        for name in self.env_whitelist:
            value = os.environ.get(name)
            if value is not None:
                env[name] = value
        for name in ("AWS_ACCESS_KEY_ID", "AWS_SECRET_ACCESS_KEY", "OPENAI_API_KEY",
                     "ANTHROPIC_API_KEY", "AZURE_OPENAI_KEY", "GOOGLE_API_KEY",
                     "GITHUB_TOKEN", "GITLAB_TOKEN", "SSH_AUTH_SOCK", "HOME", "USERPROFILE"):
            env.pop(name, None)
        if extra:
            for name, value in extra.items():
                if name in self.env_whitelist or name.startswith("AES_FIXTURE_"):
                    env[name] = value
        return env

    def to_dict(self) -> dict[str, Any]:
        return {
            "execution_mode": self.execution_mode.value,
            "network": self.network,
            "filesystem": self.filesystem,
            "env_whitelist": self.env_whitelist,
            "allowed_commands": self.allowed_commands,
            "max_memory_mb": self.max_memory_mb,
            "max_processes": self.max_processes,
            "timeout_seconds": self.timeout_seconds,
            "max_output_bytes": self.max_output_bytes,
            "max_artifact_bytes": self.max_artifact_bytes,
            "windows_isolation_limited": self.windows_isolation_limited,
            "requires_container": self.requires_container,
        }
