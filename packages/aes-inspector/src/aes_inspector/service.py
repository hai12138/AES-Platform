"""Inspector orchestration: scan -> detect -> inventory -> graph -> profiles."""

from __future__ import annotations

import json
import threading
from pathlib import Path
from typing import Any

from aes_inspector.capability import CapabilityGraphBuilder
from aes_inspector.detectors.base import (
    DetectorRegistry,
    default_registry,
    detect_all,
)
from aes_inspector.inventory_builder import InventoryBuilder
from aes_inspector.profiles import ProfileRecommender
from aes_inspector.scan.boundary import ScanLimits, SecurityBoundary
from aes_inspector.scan.inventory import FileInventory
from aes_inspector.storage.repository import InspectorRepository


class InspectorService:
    """Entry point for secure project inspection."""

    def __init__(
        self,
        repository: InspectorRepository,
        *,
        registry: DetectorRegistry | None = None,
    ) -> None:
        self.repository = repository
        self.registry = registry or default_registry()

    def inspect(
        self,
        root: str | Path,
        *,
        declared_project_id: str = "",
        limits: ScanLimits | None = None,
        extra_ignore: list[str] | None = None,
        cancel_event: threading.Event | None = None,
    ) -> dict[str, Any]:
        boundary = SecurityBoundary(root)
        inventory_scan = FileInventory(
            boundary,
            limits,
            extra_ignore=extra_ignore,
            cancel_event=cancel_event,
        )
        scan = inventory_scan.scan()
        detections = detect_all(self.registry, scan.files, scan.content)
        builder = InventoryBuilder(
            self.registry,
            declared_project_id=declared_project_id,
            root_name=boundary.root.name,
        )
        inventory = builder.build(scan, detections)
        graph = CapabilityGraphBuilder().build(inventory.project_id, detections)
        recommendations = ProfileRecommender().recommend(detections)

        self.repository.upsert_project(
            inventory.project_id,
            name=boundary.root.name,
            root_ref=inventory.project_root_ref,
        )
        self.repository.create_scan(
            scan_id=inventory.scan_id,
            project_id=inventory.project_id,
            scan_version=inventory.scan_version,
            status="COMPLETED" if not scan.partial else "PARTIAL",
            partial=scan.partial,
            interrupt_reason=scan.interrupt_reason,
            file_count=inventory.file_count,
            total_bytes=inventory.total_bytes,
            content_fingerprint=inventory.content_fingerprint,
            detector_versions=inventory.detector_versions,
            skipped=scan.skipped,
        )
        self.repository.save_files(inventory.scan_id, scan.files)
        self.repository.save_detections(inventory.scan_id, detections)
        self.repository.save_inventory(inventory)
        graph_issues = graph.validate()
        if graph_issues:
            raise RuntimeError(f"capability graph invalid: {graph_issues}")
        self.repository.save_capability_graph(
            inventory.project_id, graph.nodes, graph.edges
        )
        self.repository.save_recommendations(inventory.scan_id, recommendations)
        return {
            "project_id": inventory.project_id,
            "scan_id": inventory.scan_id,
            "status": "COMPLETED" if not scan.partial else "PARTIAL",
            "partial": scan.partial,
            "interrupt_reason": scan.interrupt_reason,
            "file_count": inventory.file_count,
            "total_bytes": inventory.total_bytes,
            "content_fingerprint": inventory.content_fingerprint,
            "skipped": scan.skipped,
            "inventory": inventory.to_dict(),
            "capabilities": inventory.capabilities,
            "unknowns": inventory.unknowns,
            "conflicts": inventory.conflicts,
            "recommendations": [
                {
                    "profile_id": recommendation.profile_id,
                    "recommendation": recommendation.recommendation.value,
                    "confidence": recommendation.confidence,
                    "evidence": recommendation.evidence,
                    "reason": recommendation.reason,
                }
                for recommendation in recommendations
            ],
        }
