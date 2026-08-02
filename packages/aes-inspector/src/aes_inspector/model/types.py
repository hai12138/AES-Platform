"""Data models for the S8 inspector."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from aes_inspector.model.enums import (
    CapabilityEdgeType,
    CapabilityNodeType,
    DetectionStatus,
    ProfileRecommendationStatus,
)


@dataclass(frozen=True)
class FileEntry:
    """Safe project-relative file reference; never an absolute path."""

    rel_path: str
    size: int
    is_binary: bool
    invalid_utf8: bool
    fingerprint: str
    permissions_risk: bool
    is_sensitive: bool
    sensitive_kind: str = ""
    language_hint: str = ""
    depth: int = 0


@dataclass(frozen=True)
class Detection:
    detection_id: str
    detector_id: str
    detector_version: str
    capability: str
    status: DetectionStatus
    confidence: float
    evidence: str
    files: list[str] = field(default_factory=list)
    locations: list[dict[str, Any]] = field(default_factory=list)
    reason: str = ""
    alternatives: list[str] = field(default_factory=list)
    diagnostics: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "detection_id": self.detection_id,
            "detector_id": self.detector_id,
            "detector_version": self.detector_version,
            "capability": self.capability,
            "status": self.status.value,
            "confidence": round(self.confidence, 3),
            "evidence": self.evidence,
            "files": self.files,
            "locations": self.locations,
            "reason": self.reason,
            "alternatives": self.alternatives,
            "diagnostics": self.diagnostics,
        }


@dataclass(frozen=True)
class CapabilityNode:
    node_id: str
    node_type: CapabilityNodeType
    label: str
    evidence: str
    confidence: float
    files: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class CapabilityEdge:
    edge_id: str
    edge_type: CapabilityEdgeType
    from_node_id: str
    to_node_id: str
    evidence: str
    confidence: float
    files: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class ProfileRecommendation:
    profile_id: str
    profile_version: str
    recommendation: ProfileRecommendationStatus
    confidence: float
    evidence: str
    reason: str
    missing_evidence: list[str] = field(default_factory=list)
    conflicting_evidence: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class ProjectInventory:
    project_id: str
    scan_id: str
    scan_version: str
    scanned_at: str
    project_root_ref: str
    languages: list[str] = field(default_factory=list)
    package_managers: list[str] = field(default_factory=list)
    frameworks: list[str] = field(default_factory=list)
    model_providers: list[str] = field(default_factory=list)
    agent_frameworks: list[str] = field(default_factory=list)
    agent_entrypoints: list[str] = field(default_factory=list)
    prompts: list[str] = field(default_factory=list)
    tools: list[str] = field(default_factory=list)
    mcp_servers: list[str] = field(default_factory=list)
    mcp_clients: list[str] = field(default_factory=list)
    rag_components: list[str] = field(default_factory=list)
    memory_components: list[str] = field(default_factory=list)
    vector_stores: list[str] = field(default_factory=list)
    databases: list[str] = field(default_factory=list)
    state_management: list[str] = field(default_factory=list)
    agent_topology: list[str] = field(default_factory=list)
    evaluation_assets: list[str] = field(default_factory=list)
    tests: list[str] = field(default_factory=list)
    observability: list[str] = field(default_factory=list)
    security_controls: list[str] = field(default_factory=list)
    deployment: list[str] = field(default_factory=list)
    ci_cd: list[str] = field(default_factory=list)
    documentation: list[str] = field(default_factory=list)
    configurations: list[str] = field(default_factory=list)
    sensitive_file_indicators: list[dict[str, Any]] = field(default_factory=list)
    capabilities: list[str] = field(default_factory=list)
    unknowns: list[str] = field(default_factory=list)
    conflicts: list[str] = field(default_factory=list)
    content_fingerprint: str = ""
    file_count: int = 0
    total_bytes: int = 0
    detector_versions: dict[str, str] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "project_id": self.project_id,
            "scan_id": self.scan_id,
            "scan_version": self.scan_version,
            "scanned_at": self.scanned_at,
            "project_root_ref": self.project_root_ref,
            "languages": self.languages,
            "package_managers": self.package_managers,
            "frameworks": self.frameworks,
            "model_providers": self.model_providers,
            "agent_frameworks": self.agent_frameworks,
            "agent_entrypoints": self.agent_entrypoints,
            "prompts": self.prompts,
            "tools": self.tools,
            "mcp_servers": self.mcp_servers,
            "mcp_clients": self.mcp_clients,
            "rag_components": self.rag_components,
            "memory_components": self.memory_components,
            "vector_stores": self.vector_stores,
            "databases": self.databases,
            "state_management": self.state_management,
            "agent_topology": self.agent_topology,
            "evaluation_assets": self.evaluation_assets,
            "tests": self.tests,
            "observability": self.observability,
            "security_controls": self.security_controls,
            "deployment": self.deployment,
            "ci_cd": self.ci_cd,
            "documentation": self.documentation,
            "configurations": self.configurations,
            "sensitive_file_indicators": self.sensitive_file_indicators,
            "capabilities": self.capabilities,
            "unknowns": self.unknowns,
            "conflicts": self.conflicts,
            "content_fingerprint": self.content_fingerprint,
            "file_count": self.file_count,
            "total_bytes": self.total_bytes,
            "detector_versions": self.detector_versions,
        }
