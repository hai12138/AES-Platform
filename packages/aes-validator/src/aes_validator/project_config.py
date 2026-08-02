""".aes project configuration: project.yaml, aes.lock, exceptions.yaml."""

from __future__ import annotations

import json
import shutil
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

import yaml

from aes_core.fs.atomic import atomic_write_bytes
from aes_validator.errors import resolution_failure


@dataclass(frozen=True)
class ProjectConfig:
    project_id: str
    profiles: list[str] = field(default_factory=list)
    exclude_paths: list[str] = field(default_factory=list)
    scan_limits: dict[str, Any] = field(default_factory=dict)
    detector_config: dict[str, Any] = field(default_factory=dict)
    validator_config: dict[str, Any] = field(default_factory=dict)
    report_policy: dict[str, Any] = field(default_factory=dict)
    parameter_overrides: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class ProjectLock:
    standard_release: str = ""
    standard_snapshot: str = ""
    profile_versions: dict[str, str] = field(default_factory=dict)
    rule_versions: dict[str, str] = field(default_factory=dict)
    parameters: dict[str, Any] = field(default_factory=dict)
    exceptions: list[str] = field(default_factory=list)
    validator_versions: dict[str, str] = field(default_factory=dict)
    retrieval_index_snapshot: str = ""
    content_hash: str = ""


def parse_project_yaml(path: Path) -> ProjectConfig:
    """Parse .aes/project.yaml; never silently fall back to guesses."""
    if not path.exists():
        return ProjectConfig(project_id="")
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as exc:
        raise resolution_failure(f"project.yaml unreadable: {exc}") from exc
    if not isinstance(data, dict):
        raise resolution_failure("project.yaml must be a mapping")
    return ProjectConfig(
        project_id=str(data.get("project_id", "")),
        profiles=list(data.get("profiles", []) or []),
        exclude_paths=list(data.get("exclude_paths", []) or []),
        scan_limits=data.get("scan_limits", {}) or {},
        detector_config=data.get("detectors", {}) or {},
        validator_config=data.get("validators", {}) or {},
        report_policy=data.get("report", {}) or {},
        parameter_overrides=data.get("parameters", {}) or {},
    )


def parse_lock_yaml(path: Path) -> ProjectLock:
    if not path.exists():
        return ProjectLock()
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as exc:
        raise resolution_failure(f"aes.lock unreadable: {exc}") from exc
    if not isinstance(data, dict):
        raise resolution_failure("aes.lock must be a mapping")
    content_hash = stable_content_hash(str(data))
    return ProjectLock(
        standard_release=str(data.get("standard", {}).get("release", "") or ""),
        standard_snapshot=str(data.get("standard", {}).get("snapshot", "") or ""),
        profile_versions=dict(data.get("profiles", {}) or {}),
        rule_versions=dict(data.get("rules", {}) or {}),
        parameters=data.get("parameters", {}) or {},
        exceptions=list(data.get("exceptions", []) or []),
        validator_versions=dict(data.get("validators", {}) or {}),
        retrieval_index_snapshot=str(
            data.get("retrieval", {}).get("index_snapshot", "") or ""
        ),
        content_hash=content_hash,
    )


def stable_content_hash(data: Any) -> str:
    from aes_validator.util import stable_hash

    return stable_hash(json.dumps(data, sort_keys=True, ensure_ascii=False), length=64)


def write_project_yaml(path: Path, config: dict[str, Any]) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    atomic_write_bytes(
        path, yaml.safe_dump(config, allow_unicode=True, sort_keys=False).encode("utf-8")
    )
    return path


def write_lock_yaml(path: Path, lock: dict[str, Any]) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    atomic_write_bytes(
        path, yaml.safe_dump(lock, allow_unicode=True, sort_keys=False).encode("utf-8")
    )
    return path
