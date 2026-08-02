"""Host, adapter, artifact and integration value objects (S11 §14-§27)."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class HostProduct:
    host_id: str
    display_name: str
    surfaces: list[str] = field(default_factory=list)
    version_range: str = ""


@dataclass(frozen=True)
class HostSurface:
    surface_id: str
    host_id: str
    label: str
    capabilities: dict[str, str] = field(default_factory=dict)


@dataclass(frozen=True)
class CapabilitySnapshot:
    host_id: str
    surface_id: str
    detected_version: str = ""
    detection_method: str = "STATIC_REGISTRY"
    capabilities: dict[str, str] = field(default_factory=dict)
    configuration_locations: list[str] = field(default_factory=list)
    confidence: str = "LOW"
    diagnostics: list[str] = field(default_factory=list)
    snapshot_id: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "host_id": self.host_id,
            "surface_id": self.surface_id,
            "detected_version": self.detected_version,
            "detection_method": self.detection_method,
            "capabilities": self.capabilities,
            "configuration_locations": self.configuration_locations,
            "confidence": self.confidence,
            "diagnostics": self.diagnostics,
            "snapshot_id": self.snapshot_id,
        }


@dataclass(frozen=True)
class AdapterSpec:
    adapter_id: str
    version: str
    host_product: str
    supported_surfaces: list[str]
    supported_version_range: str
    canonical_skill_version_range: str = ">=0.1.0"
    supported_mcp_versions: list[str] = field(default_factory=lambda: ["2025-11-25", "2026-07-28"])
    capabilities: dict[str, str] = field(default_factory=dict)
    configuration_scopes: list[str] = field(default_factory=lambda: ["project", "user"])
    installation_strategy: str = "managed"
    verification_strategy: str = "fixture-first"
    rollback_strategy: str = "backup-restore"

    def to_dict(self) -> dict[str, Any]:
        return {
            "adapter_id": self.adapter_id,
            "version": self.version,
            "host_product": self.host_product,
            "supported_surfaces": self.supported_surfaces,
            "supported_version_range": self.supported_version_range,
            "canonical_skill_version_range": self.canonical_skill_version_range,
            "supported_mcp_versions": self.supported_mcp_versions,
            "capabilities": self.capabilities,
            "configuration_scopes": self.configuration_scopes,
            "installation_strategy": self.installation_strategy,
            "verification_strategy": self.verification_strategy,
            "rollback_strategy": self.rollback_strategy,
        }


@dataclass(frozen=True)
class HostArtifact:
    host_artifact_id: str
    adapter_id: str
    adapter_version: str
    host_product: str
    host_surface: str
    host_version: str
    canonical_skill_release: str
    canonical_skill_hashes: dict[str, str]
    generated_files: list[str]
    mcp_configuration: dict[str, Any]
    instruction_configuration: dict[str, Any]
    hooks: list[dict[str, Any]]
    subagents: list[dict[str, Any]]
    plugins: list[dict[str, Any]]
    extensions: list[dict[str, Any]]
    capability_mapping: dict[str, str]
    unsupported_capabilities: list[str]
    security_policy: dict[str, Any]
    artifact_hash: str
    created_at: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "host_artifact_id": self.host_artifact_id,
            "adapter_id": self.adapter_id,
            "adapter_version": self.adapter_version,
            "host_product": self.host_product,
            "host_surface": self.host_surface,
            "host_version": self.host_version,
            "canonical_skill_release": self.canonical_skill_release,
            "canonical_skill_hashes": self.canonical_skill_hashes,
            "generated_files": self.generated_files,
            "capability_mapping": self.capability_mapping,
            "unsupported_capabilities": self.unsupported_capabilities,
            "artifact_hash": self.artifact_hash,
            "created_at": self.created_at,
        }


@dataclass
class IntegrationPlan:
    plan_id: str
    host_installation: str
    host_surface: str
    scope: str
    detected_version: str
    adapter_id: str
    capability_mapping: dict[str, str]
    files_to_create: list[dict[str, Any]] = field(default_factory=list)
    files_to_modify: list[dict[str, Any]] = field(default_factory=list)
    managed_blocks: list[dict[str, Any]] = field(default_factory=list)
    mcp_servers: list[dict[str, Any]] = field(default_factory=list)
    skills: list[dict[str, Any]] = field(default_factory=list)
    plugins: list[dict[str, Any]] = field(default_factory=list)
    extensions: list[dict[str, Any]] = field(default_factory=list)
    hooks: list[dict[str, Any]] = field(default_factory=list)
    subagents: list[dict[str, Any]] = field(default_factory=list)
    commands: list[dict[str, Any]] = field(default_factory=list)
    backups: list[str] = field(default_factory=list)
    conflicts: list[dict[str, Any]] = field(default_factory=list)
    security_effects: list[str] = field(default_factory=list)
    unsupported_capabilities: list[str] = field(default_factory=list)
    verification_steps: list[str] = field(default_factory=list)
    rollback_steps: list[str] = field(default_factory=list)
    risk_level: str = "LOW"
    immutable: bool = False

    def to_dict(self) -> dict[str, Any]:
        return {
            "plan_id": self.plan_id,
            "host_installation": self.host_installation,
            "host_surface": self.host_surface,
            "scope": self.scope,
            "detected_version": self.detected_version,
            "adapter_id": self.adapter_id,
            "capability_mapping": self.capability_mapping,
            "files_to_create": self.files_to_create,
            "files_to_modify": self.files_to_modify,
            "managed_blocks": self.managed_blocks,
            "mcp_servers": self.mcp_servers,
            "skills": self.skills,
            "plugins": self.plugins,
            "extensions": self.extensions,
            "hooks": self.hooks,
            "subagents": self.subagents,
            "commands": self.commands,
            "backups": self.backups,
            "conflicts": self.conflicts,
            "security_effects": self.security_effects,
            "unsupported_capabilities": self.unsupported_capabilities,
            "verification_steps": self.verification_steps,
            "rollback_steps": self.rollback_steps,
            "risk_level": self.risk_level,
        }


@dataclass(frozen=True)
class IntegrationLock:
    integration_id: str
    host_product: str
    host_surface: str
    host_version: str
    adapter_id: str
    adapter_version: str
    scope: str
    canonical_skill_release: str
    host_artifact_id: str
    mcp_server_version: str
    mcp_protocol_versions: list[str]
    installed_files: list[str]
    managed_blocks: list[str]
    configuration_hashes: dict[str, str]
    backup_refs: list[str]
    capability_mapping: dict[str, str]
    approved_operations: list[str]
    installed_at: str
    verified_at: str
    verification_result: str
