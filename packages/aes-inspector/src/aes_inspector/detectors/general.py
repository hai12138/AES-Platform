"""Generic language and config detectors (Docker/K8s/CI/docs/MCP/prompts)."""

from __future__ import annotations

from aes_inspector.detectors.base import Detector
from aes_inspector.model.enums import DetectionStatus
from aes_inspector.model.types import Detection, FileEntry


class OtherLanguageDetector(Detector):
    detector_id = "other-language"
    capability = "language"

    def detect(self, files, content) -> list[Detection]:
        hints: dict[str, int] = {}
        for entry in files:
            if entry.language_hint in {"go", "java", "shell", "html", "notebook"}:
                hints[entry.language_hint] = hints.get(entry.language_hint, 0) + 1
        detections = []
        for language, count in sorted(hints.items()):
            detections.append(
                self._detection(
                    f"language:{language}",
                    DetectionStatus.DETECTED if count else DetectionStatus.NOT_DETECTED,
                    0.8,
                    f"{count} {language} files",
                )
            )
        return detections


class GeneralConfigDetector(Detector):
    detector_id = "general-config"
    capability = "config"

    SIGNALS = {
        "dockerfile": ("deployment:dockerfile", ["Dockerfile", "dockerfile", "Containerfile"]),
        "docker-compose": ("deployment:docker-compose", ["docker-compose.yml", "docker-compose.yaml", "compose.yml", "compose.yaml"]),
        "kubernetes": ("deployment:kubernetes", ["k8s", "kubernetes"]),
        "github-actions": ("ci:github-actions", [".github/workflows"]),
        "gitlab-ci": ("ci:gitlab-ci", [".gitlab-ci.yml", ".gitlab-ci.yaml"]),
        "jenkins": ("ci:jenkins", ["Jenkinsfile"]),
        "makefile": ("tooling:make", ["Makefile", "makefile"]),
        "env-example": ("config:env-example", [".env.example", ".env.sample"]),
        "readme": ("docs:readme", ["README.md", "README.rst", "readme.md"]),
        "agents-md": ("docs:agents", ["AGENTS.md"]),
        "claude-md": ("docs:claude", ["CLAUDE.md"]),
        "mcp-config": ("config:mcp", ["mcp.json", "mcp.yaml", "mcp.yml", ".mcp.json"]),
        "prompt-file": ("prompt:file", ["prompts", "prompt", ".prompt"]),
        "agent-config": ("config:agent", ["agent.yaml", "agent.yml", "agents.yaml", "agents.json"]),
        "test-dir": ("testing:directory", ["tests", "test"]),
        "eval-dataset": ("evaluation:dataset", ["evaluation", "evals", "datasets"]),
        "log-config": ("observability:logging", ["logging.yaml", "log_config", "logger.py"]),
    }

    def detect(self, files, content) -> list[Detection]:
        detections: list[Detection] = []
        for key, (capability, markers) in self.SIGNALS.items():
            hits: list[str] = []
            for entry in files:
                rel = entry.rel_path
                if any(marker in rel for marker in markers):
                    hits.append(rel)
            if hits:
                detections.append(
                    self._detection(
                        capability,
                        DetectionStatus.DETECTED,
                        0.9,
                        f"{len(hits)} matching files",
                        files=hits[:8],
                    )
                )
        return detections
