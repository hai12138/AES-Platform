"""Build a versioned ProjectInventory from a scan + detector detections."""

from __future__ import annotations

from datetime import datetime, timezone

from aes_inspector.detectors.base import DetectorRegistry
from aes_inspector.model.enums import DetectionStatus
from aes_inspector.model.types import Detection, FileEntry, ProjectInventory
from aes_inspector.scan.inventory import ScanResult
from aes_inspector.util import stable_hash
from aes_inspector.version import INSPECTOR_VERSION, SCAN_VERSION


def _utcnow() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def project_logical_id(
    scan: ScanResult,
    *,
    declared_project_id: str = "",
) -> str:
    """Stable logical project id; never derived from an absolute path."""
    if declared_project_id:
        return declared_project_id
    # Prefer manifest names so moving the directory keeps the identity.
    manifest_names: list[str] = []
    for rel in scan.content:
        if rel in {"pyproject.toml", "package.json", "Cargo.toml", "go.mod"}:
            import json
            import tomllib

            try:
                if rel == "package.json":
                    data = json.loads(scan.content[rel])
                    name = data.get("name", "")
                else:
                    data = tomllib.loads(scan.content[rel])
                    name = data.get("project", {}).get("name", "")
                if name:
                    manifest_names.append(str(name))
            except Exception:
                continue
    if manifest_names:
        identity = "|".join(sorted(manifest_names))
    else:
        fingerprint = stable_hash(
            *(entry.fingerprint for entry in scan.files[:50]), length=24
        )
        identity = f"unnamed-{fingerprint}"
    return f"PRJ-{stable_hash(identity, length=16).upper()}"


class InventoryBuilder:
    """Aggregate scan artifacts and detections into a ProjectInventory."""

    def __init__(
        self,
        registry: DetectorRegistry,
        *,
        declared_project_id: str = "",
        root_name: str = "project",
    ) -> None:
        self.registry = registry
        self.declared_project_id = declared_project_id
        self.root_name = root_name

    def build(self, scan: ScanResult, detections: list[Detection]) -> ProjectInventory:
        project_id = project_logical_id(scan, declared_project_id=self.declared_project_id)
        fingerprint = stable_hash(
            *(entry.fingerprint for entry in scan.files), length=64
        )
        scan_id = "SCAN-" + stable_hash(project_id, fingerprint, length=16).upper()

        detected = [
            detection
            for detection in detections
            if detection.status
            in {DetectionStatus.DETECTED, DetectionStatus.PARTIALLY_DETECTED}
        ]
        capabilities = sorted({d.capability for d in detected})
        unknowns = sorted(
            {
                d.capability
                for d in detections
                if d.status == DetectionStatus.UNKNOWN
            }
        )
        conflicts = sorted(
            {
                d.capability
                for d in detections
                if d.status == DetectionStatus.CONFLICTING
            }
        )
        languages = sorted(
            {
                capability.split(":", 1)[1]
                for capability in capabilities
                if capability.startswith("language:")
            }
        )
        frameworks = sorted(
            {
                capability.split(":", 1)[1]
                for capability in capabilities
                if capability.startswith("framework:")
            }
        )
        providers = sorted(
            {
                capability.split(":", 1)[1]
                for capability in capabilities
                if capability.startswith("provider:")
            }
        )
        package_managers = self._package_managers(scan)
        sensitive = [
            {
                "path": entry.rel_path,
                "kind": entry.sensitive_kind,
                "permissions_risk": entry.permissions_risk,
                "fingerprint_prefix": entry.fingerprint[:12],
            }
            for entry in scan.files
            if entry.is_sensitive
        ]
        return ProjectInventory(
            project_id=project_id,
            scan_id=scan_id,
            scan_version=SCAN_VERSION,
            scanned_at=_utcnow(),
            project_root_ref=self.root_name,
            languages=languages,
            package_managers=package_managers,
            frameworks=frameworks,
            model_providers=providers,
            agent_frameworks=self._capabilities_in(capabilities, "agent"),
            agent_entrypoints=self._agent_entrypoints(scan),
            prompts=self._capabilities_in(capabilities, "prompt"),
            tools=self._capabilities_in(capabilities, "tool"),
            mcp_servers=self._capabilities_in(capabilities, "mcp:server"),
            mcp_clients=self._capabilities_in(capabilities, "mcp:client"),
            rag_components=self._capabilities_in(capabilities, "rag"),
            memory_components=self._capabilities_in(capabilities, "memory"),
            vector_stores=self._capabilities_in(capabilities, "vector"),
            databases=self._capabilities_in(capabilities, "database"),
            state_management=self._capabilities_in(capabilities, "state"),
            agent_topology=self._capabilities_in(capabilities, "topology"),
            evaluation_assets=self._capabilities_in(capabilities, "evaluation"),
            tests=self._capabilities_in(capabilities, "testing"),
            observability=self._capabilities_in(capabilities, "observability"),
            security_controls=self._capabilities_in(capabilities, "security"),
            deployment=self._capabilities_in(capabilities, "deployment"),
            ci_cd=self._capabilities_in(capabilities, "ci"),
            documentation=self._capabilities_in(capabilities, "docs"),
            configurations=self._capabilities_in(capabilities, "config"),
            sensitive_file_indicators=sensitive,
            capabilities=capabilities,
            unknowns=unknowns,
            conflicts=conflicts,
            content_fingerprint=fingerprint,
            file_count=len(scan.files),
            total_bytes=sum(entry.size for entry in scan.files),
            detector_versions=self.registry.versions(),
        )

    @staticmethod
    def _capabilities_in(capabilities: list[str], prefix: str) -> list[str]:
        return sorted(
            capability for capability in capabilities if capability.startswith(f"{prefix}:")
        )

    @staticmethod
    def _package_managers(scan: ScanResult) -> list[str]:
        managers: list[str] = []
        rels = {entry.rel_path for entry in scan.files}
        if "pyproject.toml" in rels:
            managers.append("uv" if any("uv.lock" in r for r in rels) else "pip")
            if any("poetry.lock" in r for r in rels):
                managers.append("poetry")
        if "package.json" in rels:
            if "pnpm-lock.yaml" in rels:
                managers.append("pnpm")
            elif "yarn.lock" in rels:
                managers.append("yarn")
            elif "package-lock.json" in rels:
                managers.append("npm")
            else:
                managers.append("npm")
        return sorted(set(managers))

    @staticmethod
    def _agent_entrypoints(scan: ScanResult) -> list[str]:
        rels = {entry.rel_path for entry in scan.files}
        entrypoints = [
            rel
            for rel in rels
            if rel.endswith(("agent.py", "agent.ts", "agent.js", "main.py", "cli.py"))
            or "agent" in rel.lower()
        ]
        return sorted(entrypoints)[:10]
