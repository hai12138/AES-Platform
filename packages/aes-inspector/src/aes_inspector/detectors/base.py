"""Detector interface, registry and shared helpers."""

from __future__ import annotations

import json
import re
import tomllib
from abc import ABC, abstractmethod
from typing import Any

import yaml

from aes_inspector.model.enums import DetectionStatus
from aes_inspector.model.types import Detection, FileEntry
from aes_inspector.util import stable_hash
from aes_inspector.version import DETECTOR_VERSION


class Detector(ABC):
    """Detects capabilities from scanned file content; never produces findings."""

    detector_id: str
    version: str = DETECTOR_VERSION
    capability: str

    @abstractmethod
    def detect(
        self,
        files: list[FileEntry],
        content: dict[str, str],
    ) -> list[Detection]:
        ...

    def _detection(
        self,
        capability: str,
        status: DetectionStatus,
        confidence: float,
        evidence: str,
        *,
        files: list[str] | None = None,
        locations: list[dict[str, Any]] | None = None,
        reason: str = "",
        alternatives: list[str] | None = None,
        diagnostics: list[str] | None = None,
    ) -> Detection:
        files = files or []
        detection_id = stable_hash(
            self.detector_id,
            capability,
            evidence,
            "|".join(sorted(files)),
            length=16,
        )
        return Detection(
            detection_id=detection_id,
            detector_id=self.detector_id,
            detector_version=self.version,
            capability=capability,
            status=status,
            confidence=max(0.0, min(1.0, confidence)),
            evidence=evidence,
            files=files,
            locations=locations or [],
            reason=reason,
            alternatives=alternatives or [],
            diagnostics=diagnostics or [],
        )

    @staticmethod
    def _find_lines(text: str, pattern: str, limit: int = 5) -> list[dict[str, Any]]:
        hits: list[dict[str, Any]] = []
        try:
            regex = re.compile(pattern, re.IGNORECASE)
        except re.error:
            return []
        for line_no, line in enumerate(text.splitlines(), start=1):
            if regex.search(line):
                hits.append(
                    {
                        "line": line_no,
                        "excerpt": line.strip()[:200],
                    }
                )
                if len(hits) >= limit:
                    break
        return hits


def safe_search(term: str, text: str) -> bool:
    """Regex search with literal fallback for malformed patterns."""
    try:
        return re.search(term, text, re.IGNORECASE) is not None
    except re.error:
        return term.lower() in text.lower()


class DetectorRegistry:
    """Registers detector classes and runs them independently."""

    def __init__(self) -> None:
        self._detectors: list[Detector] = []

    def register(self, detector: Detector) -> None:
        self._detectors.append(detector)

    def register_all(self, detectors: list[Detector]) -> None:
        for detector in detectors:
            self.register(detector)

    @property
    def detectors(self) -> list[Detector]:
        return list(self._detectors)

    def versions(self) -> dict[str, str]:
        return {detector.detector_id: detector.version for detector in self._detectors}


def default_registry() -> DetectorRegistry:
    from aes_inspector.detectors.agents import (
        AgentFrameworkDetector,
        AgentTopologyDetector,
        LlmProviderDetector,
        McpDetector,
        MemoryDetector,
        PromptDetector,
        RagDetector,
        ToolDetector,
    )
    from aes_inspector.detectors.general import (
        GeneralConfigDetector,
        OtherLanguageDetector,
    )
    from aes_inspector.detectors.javascript import (
        JsTsFrameworkDetector,
        JsTsLanguageDetector,
    )
    from aes_inspector.detectors.operations import (
        CicdDetector,
        DeploymentDetector,
        EvaluationDetector,
        ObservabilityDetector,
        SecurityControlDetector,
    )
    from aes_inspector.detectors.python import (
        PythonFrameworkDetector,
        PythonLanguageDetector,
        PythonToolingDetector,
    )

    registry = DetectorRegistry()
    registry.register_all(
        [
            PythonLanguageDetector(),
            PythonFrameworkDetector(),
            PythonToolingDetector(),
            JsTsLanguageDetector(),
            JsTsFrameworkDetector(),
            OtherLanguageDetector(),
            GeneralConfigDetector(),
            LlmProviderDetector(),
            AgentFrameworkDetector(),
            PromptDetector(),
            ToolDetector(),
            McpDetector(),
            RagDetector(),
            MemoryDetector(),
            AgentTopologyDetector(),
            EvaluationDetector(),
            ObservabilityDetector(),
            DeploymentDetector(),
            CicdDetector(),
            SecurityControlDetector(),
        ]
    )
    return registry


def detect_all(
    registry: DetectorRegistry,
    files: list[FileEntry],
    content: dict[str, str],
) -> list[Detection]:
    """Run every detector; detector crashes never abort the whole scan."""
    detections: list[Detection] = []
    for detector in registry.detectors:
        try:
            detections.extend(detector.detect(files, content))
        except Exception as exc:  # noqa: BLE001 - detector isolation
            detections.append(
                Detection(
                    detection_id=stable_hash(detector.detector_id, "error", str(exc)),
                    detector_id=detector.detector_id,
                    detector_version=detector.version,
                    capability=detector.capability,
                    status=DetectionStatus.UNKNOWN,
                    confidence=0.0,
                    evidence="",
                    reason="detector crashed",
                    diagnostics=[str(exc)],
                )
            )
    return detections


def load_toml(text: str) -> dict[str, Any]:
    try:
        return tomllib.loads(text)
    except tomllib.TOMLDecodeError:
        return {}


def load_json(text: str) -> dict[str, Any]:
    try:
        data = json.loads(text)
        return data if isinstance(data, dict) else {}
    except (json.JSONDecodeError, TypeError):
        return {}


def load_yaml(text: str) -> dict[str, Any]:
    try:
        data = yaml.safe_load(text)
        return data if isinstance(data, dict) else {}
    except yaml.YAMLError:
        return {}
