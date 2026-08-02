"""Persistence for the S8 inspector."""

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
    ProjectProfileSelectionModel,
    ProjectScanModel,
)
from aes_inspector.storage.repository import InspectorRepository

__all__ = [
    "ProjectModel",
    "ProjectInstanceModel",
    "ProjectScanModel",
    "ProjectFileModel",
    "ProjectFileFingerprintModel",
    "DetectorRegistryModel",
    "DetectionModel",
    "ProjectInventoryModel",
    "ProjectCapabilityModel",
    "ProjectCapabilityEdgeModel",
    "ProfileRecommendationModel",
    "ProjectProfileSelectionModel",
    "InspectorRepository",
]
