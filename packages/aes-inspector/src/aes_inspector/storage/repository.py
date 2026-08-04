"""Persistence for the S8 inspector."""

from __future__ import annotations

import json
import os
from datetime import datetime
from pathlib import Path
from typing import Any

from sqlalchemy import delete, select

from aes_inspector.model.types import (
    CapabilityEdge,
    CapabilityNode,
    Detection,
    ProfileRecommendation,
)
from aes_inspector.storage.models import (
    DetectionModel,
    DetectorRegistryModel,
    ProfileRecommendationModel,
    ProjectCapabilityEdgeModel,
    ProjectCapabilityModel,
    ProjectFileFingerprintModel,
    ProjectFileModel,
    ProjectInstanceModel,
    ProjectInventoryModel,
    ProjectModel,
    ProjectScanModel,
)
from aes_storage.engine import StorageHandle


def _now() -> datetime:
    return datetime.now().astimezone().replace(tzinfo=None)


def _normcase(path: str) -> str:
    """Case-normalize a path for comparison (case-insensitive on Windows)."""
    return os.path.normcase(path) if os.name == "nt" else path


def _dumps(data: Any) -> str:
    return json.dumps(data, ensure_ascii=False, sort_keys=True)


def _loads(value: str | None, default: Any) -> Any:
    if not value:
        return default
    try:
        return json.loads(value)
    except json.JSONDecodeError:
        return default


class InspectorRepository:
    def __init__(self, handle: StorageHandle) -> None:
        self.handle = handle

    def upsert_project(
        self, project_id: str, *, name: str, root_ref: str, root_path: str = ""
    ) -> None:
        with self.handle.session() as session:
            row = session.get(ProjectModel, project_id)
            now = _now()
            if row is None:
                session.add(
                    ProjectModel(
                        id=project_id,
                        project_id=project_id,
                        name=name,
                        root_ref=root_ref,
                        root_path=root_path,
                        created_at=now,
                        updated_at=now,
                    )
                )
            else:
                row.name = name
                row.root_ref = root_ref
                if root_path:
                    row.root_path = root_path
                row.updated_at = now

    def get_project(self, project_id: str) -> dict[str, Any] | None:
        with self.handle.session() as session:
            row = session.get(ProjectModel, project_id)
            if row is None:
                return None
            return {
                "project_id": row.project_id,
                "name": row.name,
                "root_ref": row.root_ref,
                "root_path": row.root_path,
                "created_at": row.created_at,
                "updated_at": row.updated_at,
            }

    def list_projects(self) -> list[dict[str, Any]]:
        with self.handle.session() as session:
            rows = session.scalars(
                select(ProjectModel).order_by(ProjectModel.project_id)
            ).all()
            return [
                {
                    "project_id": row.project_id,
                    "name": row.name,
                    "root_ref": row.root_ref,
                    "root_path": row.root_path,
                }
                for row in rows
            ]

    def get_project_by_path(self, root_path: str) -> dict[str, Any] | None:
        """Return the project whose full path matches, if already imported.

        On Windows the comparison is case-insensitive (drives and paths are
        case-insensitive), so ``C:\\Users\\Me\\Proj`` and
        ``c:\\users\\me\\proj`` refer to the same directory.
        """
        resolved = str(Path(root_path).expanduser().resolve())
        with self.handle.session() as session:
            candidates = session.scalars(select(ProjectModel)).all()
            for candidate in candidates:
                if _normcase(candidate.root_path) == _normcase(resolved):
                    row = candidate
                    break
            else:
                return None
            if row is None:
                return None
            return {
                "project_id": row.project_id,
                "name": row.name,
                "root_ref": row.root_ref,
                "root_path": row.root_path,
                "created_at": row.created_at,
                "updated_at": row.updated_at,
            }

    def create_scan(
        self,
        *,
        scan_id: str,
        project_id: str,
        scan_version: str,
        status: str,
        partial: bool,
        interrupt_reason: str,
        file_count: int,
        total_bytes: int,
        content_fingerprint: str,
        detector_versions: dict[str, str],
        skipped: list[dict[str, str]],
    ) -> None:
        with self.handle.session() as session:
            existing = session.get(ProjectScanModel, scan_id)
            if existing is not None:
                return
            session.add(
                ProjectScanModel(
                    id=scan_id,
                    scan_id=scan_id,
                    project_id=project_id,
                    scan_version=scan_version,
                    status=status,
                    partial=partial,
                    interrupt_reason=interrupt_reason,
                    file_count=file_count,
                    total_bytes=total_bytes,
                    content_fingerprint=content_fingerprint,
                    detector_versions=_dumps(detector_versions),
                    skipped=_dumps(skipped),
                    scanned_at=_now(),
                )
            )

    def get_scan(self, scan_id: str) -> dict[str, Any] | None:
        with self.handle.session() as session:
            row = session.get(ProjectScanModel, scan_id)
            if row is None:
                return None
            return {
                "scan_id": row.scan_id,
                "project_id": row.project_id,
                "scan_version": row.scan_version,
                "status": row.status,
                "partial": row.partial,
                "interrupt_reason": row.interrupt_reason,
                "file_count": row.file_count,
                "total_bytes": row.total_bytes,
                "content_fingerprint": row.content_fingerprint,
                "detector_versions": _loads(row.detector_versions, {}),
                "skipped": _loads(row.skipped, []),
                "scanned_at": row.scanned_at,
            }

    def latest_scan(self, project_id: str) -> dict[str, Any] | None:
        with self.handle.session() as session:
            row = session.scalar(
                select(ProjectScanModel)
                .where(ProjectScanModel.project_id == project_id)
                .order_by(ProjectScanModel.scanned_at.desc())
            )
            return self.get_scan(row.scan_id) if row else None

    def save_files(
        self,
        scan_id: str,
        entries: list[Any],
    ) -> None:
        with self.handle.session() as session:
            session.execute(
                delete(ProjectFileModel).where(ProjectFileModel.scan_id == scan_id)
            )
            session.execute(
                delete(ProjectFileFingerprintModel).where(
                    ProjectFileFingerprintModel.scan_id == scan_id
                )
            )
            for index, entry in enumerate(entries):
                session.add(
                    ProjectFileModel(
                        id=f"pf-{scan_id}-{index}",
                        scan_id=scan_id,
                        rel_path=entry.rel_path,
                        size=entry.size,
                        is_binary=entry.is_binary,
                        invalid_utf8=entry.invalid_utf8,
                        language_hint=entry.language_hint,
                        depth=entry.depth,
                    )
                )
                session.add(
                    ProjectFileFingerprintModel(
                        id=f"pp-{scan_id}-{index}",
                        scan_id=scan_id,
                        rel_path=entry.rel_path,
                        fingerprint=entry.fingerprint,
                        permissions_risk=entry.permissions_risk,
                        is_sensitive=entry.is_sensitive,
                        sensitive_kind=entry.sensitive_kind,
                    )
                )

    def save_detections(self, scan_id: str, detections: list[Detection]) -> None:
        with self.handle.session() as session:
            session.execute(
                delete(DetectionModel).where(DetectionModel.scan_id == scan_id)
            )
            for index, detection in enumerate(detections):
                session.add(
                    DetectionModel(
                        id=f"det-{scan_id}-{index}",
                        scan_id=scan_id,
                        detection_id=detection.detection_id,
                        detector_id=detection.detector_id,
                        detector_version=detection.detector_version,
                        capability=detection.capability,
                        status=detection.status.value,
                        confidence=detection.confidence,
                        evidence=detection.evidence,
                        files=_dumps(detection.files),
                        locations=_dumps(detection.locations),
                        reason=detection.reason,
                        alternatives=_dumps(detection.alternatives),
                        diagnostics=_dumps(detection.diagnostics),
                        created_at=_now(),
                    )
                )

    def save_inventory(self, inventory: Any) -> None:
        with self.handle.session() as session:
            session.execute(
                delete(ProjectInventoryModel).where(
                    ProjectInventoryModel.scan_id == inventory.scan_id
                )
            )
            session.add(
                ProjectInventoryModel(
                    id=f"pi-{inventory.scan_id}",
                    scan_id=inventory.scan_id,
                    project_id=inventory.project_id,
                    payload=_dumps(inventory.to_dict()),
                    content_fingerprint=inventory.content_fingerprint,
                    created_at=_now(),
                )
            )

    def get_inventory(self, scan_id: str) -> dict[str, Any] | None:
        with self.handle.session() as session:
            row = session.scalar(
                select(ProjectInventoryModel).where(
                    ProjectInventoryModel.scan_id == scan_id
                )
            )
            if row is None:
                return None
            return _loads(row.payload, {})

    def save_capability_graph(
        self,
        project_id: str,
        nodes: list[CapabilityNode],
        edges: list[CapabilityEdge],
    ) -> None:
        with self.handle.session() as session:
            session.execute(
                delete(ProjectCapabilityModel).where(
                    ProjectCapabilityModel.project_id == project_id
                )
            )
            session.execute(
                delete(ProjectCapabilityEdgeModel).where(
                    ProjectCapabilityEdgeModel.project_id == project_id
                )
            )
            for node in nodes:
                session.add(
                    ProjectCapabilityModel(
                        id=f"pc-{project_id}-{node.node_id[:40]}",
                        project_id=project_id,
                        node_id=node.node_id,
                        node_type=node.node_type.value,
                        label=node.label,
                        evidence=node.evidence,
                        confidence=node.confidence,
                        files=_dumps(node.files),
                    )
                )
            for edge in edges:
                session.add(
                    ProjectCapabilityEdgeModel(
                        id=f"pe-{project_id}-{edge.edge_id[:40]}",
                        project_id=project_id,
                        edge_id=edge.edge_id,
                        edge_type=edge.edge_type.value,
                        from_node_id=edge.from_node_id,
                        to_node_id=edge.to_node_id,
                        evidence=edge.evidence,
                        confidence=edge.confidence,
                        files=_dumps(edge.files),
                    )
                )

    def save_recommendations(
        self, scan_id: str, recommendations: list[ProfileRecommendation]
    ) -> None:
        with self.handle.session() as session:
            session.execute(
                delete(ProfileRecommendationModel).where(
                    ProfileRecommendationModel.scan_id == scan_id
                )
            )
            for index, recommendation in enumerate(recommendations):
                session.add(
                    ProfileRecommendationModel(
                        id=f"pr-{scan_id}-{index}",
                        scan_id=scan_id,
                        profile_id=recommendation.profile_id,
                        profile_version=recommendation.profile_version,
                        recommendation=recommendation.recommendation.value,
                        confidence=recommendation.confidence,
                        evidence=recommendation.evidence,
                        reason=recommendation.reason,
                        missing_evidence=_dumps(recommendation.missing_evidence),
                        conflicting_evidence=_dumps(
                            recommendation.conflicting_evidence
                        ),
                    )
                )

    def save_profile_selection(
        self, project_id: str, profile_id: str, *, source: str
    ) -> None:
        with self.handle.session() as session:
            existing = session.scalar(
                select(ProjectProfileSelectionModel).where(
                    ProjectProfileSelectionModel.project_id == project_id,
                    ProjectProfileSelectionModel.profile_id == profile_id,
                )
            )
            if existing is None:
                session.add(
                    ProjectProfileSelectionModel(
                        id=f"ps-{project_id}-{profile_id[:40]}",
                        project_id=project_id,
                        profile_id=profile_id,
                        source=source,
                        created_at=_now(),
                    )
                )
