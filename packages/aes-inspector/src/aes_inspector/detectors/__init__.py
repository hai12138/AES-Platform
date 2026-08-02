"""Detector plugin system (S8)."""

from aes_inspector.detectors.base import (
    Detector,
    DetectorRegistry,
    default_registry,
    detect_all,
)
from aes_inspector.detectors.python import (
    PythonFrameworkDetector,
    PythonLanguageDetector,
    PythonToolingDetector,
)
from aes_inspector.detectors.javascript import (
    JsTsFrameworkDetector,
    JsTsLanguageDetector,
)
from aes_inspector.detectors.general import (
    GeneralConfigDetector,
    OtherLanguageDetector,
)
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
from aes_inspector.detectors.operations import (
    CicdDetector,
    DeploymentDetector,
    EvaluationDetector,
    ObservabilityDetector,
    SecurityControlDetector,
)

__all__ = [
    "Detector",
    "DetectorRegistry",
    "default_registry",
    "detect_all",
    "PythonLanguageDetector",
    "PythonFrameworkDetector",
    "PythonToolingDetector",
    "JsTsLanguageDetector",
    "JsTsFrameworkDetector",
    "GeneralConfigDetector",
    "OtherLanguageDetector",
    "LlmProviderDetector",
    "AgentFrameworkDetector",
    "PromptDetector",
    "ToolDetector",
    "McpDetector",
    "RagDetector",
    "MemoryDetector",
    "AgentTopologyDetector",
    "EvaluationDetector",
    "ObservabilityDetector",
    "DeploymentDetector",
    "CicdDetector",
    "SecurityControlDetector",
]
