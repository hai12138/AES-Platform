"""Skill data models."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from aes_skills.model.enums import SkillStatus


@dataclass(frozen=True)
class SkillSource:
    skill_id: str
    version: str
    name: str
    title: str
    description: str
    status: SkillStatus = SkillStatus.DRAFT
    workflow_id: str = ""
    workflow_version: str = ""
    trigger_policy: dict[str, Any] = field(default_factory=dict)
    invocation_policy: dict[str, Any] = field(default_factory=dict)
    required_capabilities: list[str] = field(default_factory=list)
    optional_capabilities: list[str] = field(default_factory=list)
    inputs: list[str] = field(default_factory=list)
    outputs: list[str] = field(default_factory=list)
    standard_dependencies: list[str] = field(default_factory=list)
    knowledge_dependencies: list[str] = field(default_factory=list)
    scripts: list[str] = field(default_factory=list)
    references: list[str] = field(default_factory=list)
    assets: list[str] = field(default_factory=list)
    security_policy: dict[str, Any] = field(default_factory=dict)
    context_budget: int = 8000
    compatibility: dict[str, Any] = field(default_factory=dict)
    maintainer: str = "aes"
    content_hash: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "skill_id": self.skill_id,
            "version": self.version,
            "name": self.name,
            "title": self.title,
            "description": self.description,
            "status": self.status.value,
            "workflow_id": self.workflow_id,
            "workflow_version": self.workflow_version,
            "trigger_policy": self.trigger_policy,
            "invocation_policy": self.invocation_policy,
            "required_capabilities": self.required_capabilities,
            "optional_capabilities": self.optional_capabilities,
            "inputs": self.inputs,
            "outputs": self.outputs,
            "standard_dependencies": self.standard_dependencies,
            "knowledge_dependencies": self.knowledge_dependencies,
            "scripts": self.scripts,
            "references": self.references,
            "assets": self.assets,
            "security_policy": self.security_policy,
            "context_budget": self.context_budget,
            "compatibility": self.compatibility,
            "maintainer": self.maintainer,
            "content_hash": self.content_hash,
        }


@dataclass(frozen=True)
class SkillArtifact:
    skill_id: str
    version: str
    artifact_hash: str
    build_id: str
    files: dict[str, str] = field(default_factory=dict)  # rel path -> sha256
    manifest: dict[str, Any] = field(default_factory=dict)
    built_at: datetime | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "skill_id": self.skill_id,
            "version": self.version,
            "artifact_hash": self.artifact_hash,
            "build_id": self.build_id,
            "files": self.files,
            "manifest": self.manifest,
            "built_at": self.built_at.isoformat() if self.built_at else "",
        }
