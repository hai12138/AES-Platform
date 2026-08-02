"""JavaScript/TypeScript language and framework detectors."""

from __future__ import annotations

from aes_inspector.detectors.base import Detector, load_json
from aes_inspector.model.enums import DetectionStatus
from aes_inspector.model.types import Detection, FileEntry


class JsTsLanguageDetector(Detector):
    detector_id = "jsts-language"
    capability = "language:javascript-typescript"

    def detect(self, files, content) -> list[Detection]:
        hits = [
            entry.rel_path
            for entry in files
            if entry.rel_path.endswith((".js", ".jsx", ".ts", ".tsx"))
            or entry.rel_path in {"package.json", "tsconfig.json"}
        ]
        if hits:
            return [
                self._detection(
                    self.capability,
                    DetectionStatus.DETECTED,
                    0.9,
                    f"{len(hits)} js/ts artifacts",
                    files=hits[:10],
                )
            ]
        return [
            self._detection(
                self.capability,
                DetectionStatus.NOT_DETECTED,
                0.0,
                "no js/ts artifacts",
            )
        ]


JS_FRAMEWORKS = {
    "next": "framework:nextjs",
    "react": "framework:react",
    "langchain": "framework:langchain-js",
    "@langchain/core": "framework:langchain-js",
    "openai": "provider:openai",
    "@anthropic-ai/sdk": "provider:anthropic",
    "@modelcontextprotocol/sdk": "framework:mcp-sdk",
    "ai": "framework:ai-sdk",
    "vitest": "tooling:vitest",
    "jest": "tooling:jest",
    "eslint": "tooling:eslint",
    "typescript": "language:typescript",
}


class JsTsFrameworkDetector(Detector):
    detector_id = "jsts-framework"
    capability = "framework"

    def detect(self, files, content) -> list[Detection]:
        deps: set[str] = set()
        dep_files: dict[str, list[str]] = {}
        for entry in files:
            rel = entry.rel_path
            if rel == "package.json" and rel in content:
                data = load_json(content[rel])
                for section in ("dependencies", "devDependencies", "peerDependencies"):
                    items = data.get(section, {})
                    if isinstance(items, dict):
                        for name in items:
                            deps.add(str(name).lower())
                            dep_files.setdefault(str(name).lower(), []).append(rel)
            elif rel == "tsconfig.json" and rel in content:
                deps.add("typescript")
                dep_files.setdefault("typescript", []).append(rel)
        detections: list[Detection] = []
        for key, capability in JS_FRAMEWORKS.items():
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
                    "framework:js-core",
                    DetectionStatus.NOT_DETECTED,
                    0.0,
                    "no recognized js frameworks",
                )
            )
        return detections
