"""Operational detectors: evaluation, observability, deployment, CI, security."""

from __future__ import annotations

from aes_inspector.detectors.base import Detector
from aes_inspector.model.enums import DetectionStatus
from aes_inspector.model.types import Detection, FileEntry


class EvaluationDetector(Detector):
    detector_id = "evaluation"
    capability = "evaluation"

    def detect(self, files, content) -> list[Detection]:
        test_dirs = [
            entry.rel_path
            for entry in files
            if entry.rel_path.startswith(("tests/", "test/", "spec/", "__tests__/"))
        ]
        eval_files = [
            rel
            for rel in content
            if "eval" in rel.lower() or "benchmark" in rel.lower()
        ]
        gate_signals = [
            rel
            for rel, text in content.items()
            if "gate" in text.lower() or "threshold" in text.lower() or "acceptance" in text.lower()
        ]
        detections = []
        if test_dirs:
            detections.append(
                self._detection(
                    "evaluation:tests",
                    DetectionStatus.DETECTED,
                    0.9,
                    f"{len(test_dirs)} test files",
                    files=test_dirs[:10],
                )
            )
        if eval_files:
            detections.append(
                self._detection(
                    "evaluation:dataset",
                    DetectionStatus.DETECTED,
                    0.9,
                    f"{len(eval_files)} evaluation assets",
                    files=eval_files[:10],
                )
            )
        if gate_signals:
            detections.append(
                self._detection(
                    "evaluation:gates",
                    DetectionStatus.DETECTED,
                    0.75,
                    f"gate/threshold signals in {len(gate_signals)} files",
                    files=gate_signals[:8],
                )
            )
        return detections or [
            self._detection(
                "evaluation",
                DetectionStatus.NOT_DETECTED,
                0.0,
                "no evaluation assets",
            )
        ]


class ObservabilityDetector(Detector):
    detector_id = "observability"
    capability = "observability"

    def detect(self, files, content) -> list[Detection]:
        hits = [
            rel
            for rel, text in content.items()
            if any(
                s in text.lower()
                for s in ["logging", "logger.", "tracing", "opentelemetry", "otel", "structured_log", "langsmith", "langfuse"]
            )
        ]
        if hits:
            return [
                self._detection(
                    "observability:logging-tracing",
                    DetectionStatus.DETECTED,
                    0.75,
                    f"observability signals in {len(hits)} files",
                    files=hits[:10],
                )
            ]
        return [
            self._detection(
                "observability",
                DetectionStatus.NOT_DETECTED,
                0.0,
                "no observability signals",
            )
        ]


class DeploymentDetector(Detector):
    detector_id = "deployment"
    capability = "deployment"

    def detect(self, files, content) -> list[Detection]:
        hits = [
            entry.rel_path
            for entry in files
            if entry.rel_path.lower().endswith(("dockerfile", "compose.yaml", "compose.yml", "docker-compose.yaml", "docker-compose.yml"))
            or "kubernetes" in entry.rel_path.lower()
            or entry.rel_path.startswith(("k8s/", "deploy/", "helm/"))
        ]
        if hits:
            return [
                self._detection(
                    "deployment:targets",
                    DetectionStatus.DETECTED,
                    0.85,
                    f"{len(hits)} deployment artifacts",
                    files=hits[:10],
                )
            ]
        return [
            self._detection(
                "deployment",
                DetectionStatus.NOT_DETECTED,
                0.0,
                "no deployment artifacts",
            )
        ]


class CicdDetector(Detector):
    detector_id = "cicd"
    capability = "ci-cd"

    def detect(self, files, content) -> list[Detection]:
        hits = [
            entry.rel_path
            for entry in files
            if ".github/workflows/" in entry.rel_path
            or entry.rel_path in {".gitlab-ci.yml", ".gitlab-ci.yaml", "Jenkinsfile", ".circleci/config.yml"}
            or entry.rel_path.startswith(".github/workflows/")
        ]
        if hits:
            return [
                self._detection(
                    "ci:workflows",
                    DetectionStatus.DETECTED,
                    0.9,
                    f"{len(hits)} CI workflow files",
                    files=hits[:10],
                )
            ]
        return [
            self._detection(
                "ci-cd",
                DetectionStatus.NOT_DETECTED,
                0.0,
                "no CI artifacts",
            )
        ]


class SecurityControlDetector(Detector):
    detector_id = "security-control"
    capability = "security-control"

    def detect(self, files, content) -> list[Detection]:
        signals = {
            "approval_gate": ["approve", "approval", "confirm", "require_confirmation"],
            "permission_check": ["has_permission", "authorize", "authorization", "rbac", "require_role"],
            "input_validation": ["pydantic", "validate", "schema", "input_schema"],
            "secret_handling": ["getenv", "os.environ", "secret", "vault", "keyring"],
            "path_safety": ["resolve_path", "safe_path", "path_traversal", "within_root"],
        }
        detections: list[Detection] = []
        for name, terms in signals.items():
            hits = [
                rel
                for rel, text in content.items()
                if any(term.lower() in text.lower() for term in terms)
            ]
            if hits:
                detections.append(
                    self._detection(
                        f"security:{name}",
                        DetectionStatus.DETECTED,
                        0.6 + 0.05 * min(len(hits), 6),
                        f"{len(hits)} files with {name} signals",
                        files=hits[:8],
                    )
                )
        return detections or [
            self._detection(
                "security-control",
                DetectionStatus.NOT_DETECTED,
                0.0,
                "no security control signals",
            )
        ]
