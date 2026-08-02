"""S8 detector tests."""

from __future__ import annotations

from pathlib import Path

from aes_inspector.detectors import default_registry, detect_all
from aes_inspector.model.enums import DetectionStatus
from aes_inspector.scan.boundary import SecurityBoundary
from aes_inspector.scan.inventory import FileInventory
from tests.fixtures.project_helpers import write_project


def _detect(tmp_path: Path, files: dict[str, str]):
    project = write_project(tmp_path / "p", files)
    scan = FileInventory(SecurityBoundary(project)).scan()
    return detect_all(default_registry(), scan.files, scan.content)


def _statuses(detections, prefix: str) -> set[str]:
    return {
        detection.status.value
        for detection in detections
        if detection.capability.startswith(prefix)
    }


def test_python_detectors(tmp_path: Path) -> None:
    detections = _detect(
        tmp_path,
        {
            "pyproject.toml": (
                "[project]\ndependencies = ['fastapi', 'langchain', 'openai']\n"
                "[tool.pytest.ini_options]\n[tool.ruff]\n"
            ),
            "app.py": "from fastapi import FastAPI\n",
        },
    )
    assert "DETECTED" in _statuses(detections, "language:python")
    assert "DETECTED" in _statuses(detections, "framework:fastapi")
    assert "DETECTED" in _statuses(detections, "framework:langchain")
    assert "DETECTED" in _statuses(detections, "provider:openai")
    assert "DETECTED" in _statuses(detections, "tooling:python")


def test_jsts_detectors(tmp_path: Path) -> None:
    detections = _detect(
        tmp_path,
        {
            "package.json": (
                '{"name":"web","dependencies":{"next":"13","openai":"4",'
                '"@anthropic-ai/sdk":"0.9"},"devDependencies":{"vitest":"1"}}'
            ),
            "app.ts": "export const x = 1;\n",
        },
    )
    assert "DETECTED" in _statuses(detections, "language:javascript-typescript")
    assert "DETECTED" in _statuses(detections, "framework:nextjs")
    assert "DETECTED" in _statuses(detections, "provider:anthropic")
    assert "DETECTED" in _statuses(detections, "tooling:vitest")


def test_agent_capability_detectors(tmp_path: Path) -> None:
    detections = _detect(
        tmp_path,
        {
            "agent.py": (
                "from langgraph import StateGraph\n"
                "from langchain.tools import tool\n"
                "@tool\n"
                "def lookup(q):\n"
                "    return vectorstore.similarity_search(q, top_k=3)\n"
                "client = OpenAI()\n"
                "memory = ConversationBufferMemory()\n"
            ),
            "mcp_server.py": "from mcp.server.fastmcp import FastMCP\nmcp = FastMCP('x')\n",
        },
    )
    assert "DETECTED" in _statuses(detections, "framework:langgraph")
    assert "DETECTED" in _statuses(detections, "tool:tool_definition")
    assert "DETECTED" in _statuses(detections, "rag:pipeline")
    assert "DETECTED" in _statuses(detections, "memory:component")
    assert "DETECTED" in _statuses(detections, "mcp:server")


def test_rag_requires_multiple_signals(tmp_path: Path) -> None:
    # Dependency alone is not a RAG pipeline.
    detections = _detect(
        tmp_path,
        {
            "pyproject.toml": "[project]\ndependencies = ['chromadb']\n",
            "app.py": "import chromadb\n",
        },
    )
    rag = [d for d in detections if d.capability.startswith("rag")]
    assert not any(d.status == DetectionStatus.DETECTED for d in rag)
    assert any(d.status == DetectionStatus.PARTIALLY_DETECTED for d in rag)


def test_general_and_operations_detectors(tmp_path: Path) -> None:
    detections = _detect(
        tmp_path,
        {
            "Dockerfile": "FROM python:3.12\n",
            ".github/workflows/ci.yml": "name: CI\non: push\n",
            "Makefile": "test:\n\tpytest\n",
            "AGENTS.md": "# Agent\n",
            "tests/test_x.py": "def test_x():\n    assert True\n",
            "mcp.json": '{"mcpServers": {}}',
        },
    )
    assert "DETECTED" in _statuses(detections, "deployment:dockerfile")
    assert "DETECTED" in _statuses(detections, "ci:github-actions")
    assert "DETECTED" in _statuses(detections, "docs:agents")
    assert "DETECTED" in _statuses(detections, "evaluation:tests")
    assert "DETECTED" in _statuses(detections, "config:mcp")


def test_detector_crash_isolated(tmp_path: Path) -> None:
    from aes_inspector.detectors.base import Detector, DetectorRegistry

    class Boom(Detector):
        detector_id = "boom"
        capability = "boom"

        def detect(self, files, content):
            raise RuntimeError("boom")

    registry = DetectorRegistry()
    registry.register(Boom())
    project = write_project(tmp_path / "p", {"a.py": "x"})
    scan = FileInventory(SecurityBoundary(project)).scan()
    detections = detect_all(registry, scan.files, scan.content)
    assert detections[0].status == DetectionStatus.UNKNOWN
    assert "boom" in detections[0].diagnostics[0]
