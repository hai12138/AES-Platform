"""Python language, framework and tooling detectors (no imports/execution)."""

from __future__ import annotations

from aes_inspector.detectors.base import Detector, load_toml
from aes_inspector.model.enums import DetectionStatus
from aes_inspector.model.types import Detection, FileEntry


class PythonLanguageDetector(Detector):
    detector_id = "python-language"
    capability = "language:python"

    def detect(self, files, content) -> list[Detection]:
        py_files = [f for f in files if f.rel_path.endswith(".py")]
        markers = {"pyproject.toml", "setup.py", "setup.cfg", "requirements.txt"}
        marker_hits = [f for f in files if f.rel_path in markers or "requirements-" in f.rel_path]
        if py_files:
            status = DetectionStatus.DETECTED
            confidence = min(1.0, 0.6 + 0.05 * min(len(py_files), 8))
            evidence = f"{len(py_files)} .py files"
        elif marker_hits:
            status = DetectionStatus.PARTIALLY_DETECTED
            confidence = 0.7
            evidence = "python project markers present"
        else:
            status = DetectionStatus.NOT_DETECTED
            confidence = 0.0
            evidence = "no python artifacts"
        return [
            self._detection(
                self.capability,
                status,
                confidence,
                evidence,
                files=[f.rel_path for f in (py_files[:5] + marker_hits)],
            )
        ]


PYTHON_FRAMEWORKS = {
    "fastapi": "framework:fastapi",
    "pydantic": "framework:pydantic",
    "sqlalchemy": "framework:sqlalchemy",
    "alembic": "framework:alembic",
    "langchain": "framework:langchain",
    "langgraph": "framework:langgraph",
    "autogen": "framework:autogen",
    "crewai": "framework:crewai",
    "llama-index": "framework:llamaindex",
    "llama_index": "framework:llamaindex",
    "openai": "provider:openai",
    "anthropic": "provider:anthropic",
    "ollama": "provider:ollama",
    "mcp": "framework:mcp-sdk",
}


class PythonFrameworkDetector(Detector):
    detector_id = "python-framework"
    capability = "framework"

    def detect(self, files, content) -> list[Detection]:
        deps: set[str] = set()
        dep_files: dict[str, list[str]] = {}
        for entry in files:
            rel = entry.rel_path
            if rel == "pyproject.toml" and rel in content:
                data = load_toml(content[rel])
                project = data.get("project", {})
                for section_name in ("dependencies", "optional-dependencies"):
                    section = project.get(section_name, {})
                    if isinstance(section, dict):
                        for group in section.values():
                            if isinstance(group, list):
                                for item in group:
                                    name = _dep_name(item)
                                    if name:
                                        deps.add(name)
                                        dep_files.setdefault(name, []).append(rel)
                    elif isinstance(section, list):
                        for item in section:
                            name = _dep_name(item)
                            if name:
                                deps.add(name)
                                dep_files.setdefault(name, []).append(rel)
            elif rel.endswith(".txt") and "requirements" in rel and rel in content:
                for line in content[rel].splitlines():
                    line = line.strip()
                    if not line or line.startswith(("#", "-", "--")):
                        continue
                    name = line.split("==")[0].split(">=")[0].split("[")[0].strip().lower()
                    if name:
                        deps.add(name)
                        dep_files.setdefault(name, []).append(rel)
            elif rel in {"setup.py", "setup.cfg"} and rel in content:
                for key in PYTHON_FRAMEWORKS:
                    if key in content[rel].lower():
                        deps.add(key)
                        dep_files.setdefault(key, []).append(rel)
        detections: list[Detection] = []
        for key, capability in PYTHON_FRAMEWORKS.items():
            if key in deps:
                detections.append(
                    self._detection(
                        capability,
                        DetectionStatus.DETECTED,
                        0.9,
                        f"dependency declared: {key}",
                        files=dep_files[key],
                    )
                )
        if not detections:
            detections.append(
                self._detection(
                    "framework:python-core",
                    DetectionStatus.NOT_DETECTED,
                    0.0,
                    "no recognized python framework dependencies",
                )
            )
        return detections


def _dep_name(item: object) -> str:
    value = str(item)
    name = value.split("[")[0].split(";")[0].strip().lower()
    return name if name else ""


class PythonToolingDetector(Detector):
    detector_id = "python-tooling"
    capability = "tooling:python"

    def detect(self, files, content) -> list[Detection]:
        signals: list[str] = []
        files_hit: list[str] = []
        for entry in files:
            rel = entry.rel_path
            if rel == "pyproject.toml" and rel in content:
                data = load_toml(content[rel])
                tool = data.get("tool", {})
                if "pytest" in tool or "pytest" in content[rel]:
                    signals.append("pytest")
                    files_hit.append(rel)
                if "ruff" in tool:
                    signals.append("ruff")
                    files_hit.append(rel)
                if "mypy" in tool or "pyright" in tool:
                    signals.append("typing")
                    files_hit.append(rel)
            elif rel in {"pytest.ini", "tox.ini", ".pytest.ini", "conftest.py", "requirements-dev.txt"}:
                signals.append("pytest")
                files_hit.append(rel)
            elif rel == ".ruff.toml" or rel.endswith("ruff.toml"):
                signals.append("ruff")
                files_hit.append(rel)
            elif rel in {"mypy.ini", ".mypy.ini", "pyrightconfig.json"}:
                signals.append("typing")
                files_hit.append(rel)
        status = (
            DetectionStatus.DETECTED
            if signals
            else DetectionStatus.NOT_DETECTED
        )
        return [
            self._detection(
                self.capability,
                status,
                min(1.0, 0.5 + 0.2 * len(set(signals))),
                "python tooling: " + (", ".join(sorted(set(signals))) or "none"),
                files=files_hit,
            )
        ]
