"""Environment fingerprinting and preparation records (S5)."""

from __future__ import annotations

import locale
import os
import platform
import sys
from datetime import datetime, timezone
from pathlib import Path

from aes_experiments.harness.base import Workspace
from aes_experiments.harness.workspace import WorkspaceProviderImpl
from aes_experiments.model import EnvironmentFingerprint, ExperimentManifest

# Sensitive / credential / proxy variables are never passed to child processes.
SENSITIVE_ENV_PREFIXES = (
    "AWS_",
    "AZURE_",
    "GOOGLE_",
    "GCP_",
    "OPENAI_",
    "ANTHROPIC_",
    "HF_",
    "HUGGINGFACE_",
    "GITHUB_",
    "GITLAB_",
    "BITBUCKET_",
    "KUBERNETES_",
    "CI_",
)
SENSITIVE_ENV_NAMES = (
    "TOKEN",
    "TOKENS",
    "SECRET",
    "SECRETS",
    "PASSWORD",
    "PASSWD",
    "API_KEY",
    "APIKEY",
    "ACCESS_KEY",
    "PRIVATE_KEY",
    "SSH_AUTH_SOCK",
    "GIT_ASKPASS",
    "SSH_ASKPASS",
    "http_proxy",
    "https_proxy",
    "all_proxy",
    "no_proxy",
    "HTTP_PROXY",
    "HTTPS_PROXY",
    "ALL_PROXY",
    "NO_PROXY",
)
ALLOWED_ENV_NAMES = (
    "PATH",
    "SYSTEMROOT",
    "SYSTEMDRIVE",
    "WINDIR",
    "TEMP",
    "TMP",
    "LANG",
    "LANGUAGE",
    "LC_ALL",
    "LC_CTYPE",
    "PYTHONIOENCODING",
    "PYTHONUNBUFFERED",
    "PYTHONHASHSEED",
    "VIRTUAL_ENV",
    "COMSPEC",
    "PATHEXT",
    "USERPROFILE",
    "PROCESSOR_ARCHITECTURE",
    "NUMBER_OF_PROCESSORS",
)


def build_child_env(workspace_root: Path, allowlist: set[str] | None = None) -> dict[str, str]:
    """Build a sanitized environment: allowlist only, credentials/proxies dropped.

    HOME/USERPROFILE point at the workspace so child processes cannot silently
    read user home secrets.
    """
    allowed = set(ALLOWED_ENV_NAMES) | set(allowlist or ())
    env: dict[str, str] = {}
    for name, value in os.environ.items():
        if name in allowed:
            env[name] = value
    env["HOME"] = str(workspace_root)
    env["USERPROFILE"] = str(workspace_root)
    env["PYTHONUNBUFFERED"] = "1"
    return env


def is_sensitive_env(name: str) -> bool:
    upper = name.upper()
    if any(upper.startswith(prefix) for prefix in SENSITIVE_ENV_PREFIXES):
        return True
    return name in SENSITIVE_ENV_NAMES or upper in {item.upper() for item in SENSITIVE_ENV_NAMES}


class LocalEnvironmentProvider:
    """Records a deterministic environment fingerprint without installing anything."""

    def __init__(
        self,
        workspace_provider: WorkspaceProviderImpl,
        *,
        runner_version: str = "0.1.0",
        harness_version: str = "0.1.0",
    ) -> None:
        self.workspace_provider = workspace_provider
        self.runner_version = runner_version
        self.harness_version = harness_version

    def prepare(self, manifest: ExperimentManifest, workspace: Workspace) -> EnvironmentFingerprint:
        now = datetime.now(timezone.utc).astimezone()
        fingerprint = EnvironmentFingerprint(
            os=platform.system() or "unknown",
            python_version=platform.python_version(),
            architecture=platform.machine() or "unknown",
            package_manager="uv" if _tool_available("uv") else None,
            lock_file=str(manifest.environment.get("lock_file")) if manifest.environment else None,
            dependency_versions=dict(manifest.environment.get("dependency_versions") or {}),
            model_versions=dict(manifest.environment.get("model_versions") or {}),
            dataset_versions=dict(manifest.environment.get("dataset_versions") or {}),
            env_var_names=sorted(
                name for name in os.environ if is_sensitive_env(name)
            ),
            gpu=manifest.hardware.get("gpu") if manifest.hardware else None,
            cpu=manifest.hardware.get("cpu") if manifest.hardware else None,
            locale=locale.getlocale()[0],
            timezone=str(now.tzinfo),
            random_seed=int(manifest.environment.get("seed")) if manifest.environment and manifest.environment.get("seed") else None,
            git_commit=manifest.environment.get("git_commit") if manifest.environment else None,
            runner_version=self.runner_version,
            harness_version=self.harness_version,
        )
        fingerprint_hash = fingerprint.compute_hash()
        from dataclasses import replace

        return replace(fingerprint, fingerprint_hash=fingerprint_hash)


def _tool_available(name: str) -> bool:
    from shutil import which

    return which(name) is not None
