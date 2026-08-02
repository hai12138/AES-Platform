"""S8 inventory builder and capability graph tests."""

from __future__ import annotations

from pathlib import Path

from aes_inspector.capability import CapabilityGraphBuilder
from aes_inspector.detectors import default_registry, detect_all
from aes_inspector.inventory_builder import InventoryBuilder, project_logical_id
from aes_inspector.scan.boundary import SecurityBoundary
from aes_inspector.scan.inventory import FileInventory
from tests.fixtures.project_helpers import write_project


def test_project_logical_id_from_manifest(tmp_path: Path) -> None:
    project = write_project(
        tmp_path / "p",
        {
            "pyproject.toml": "[project]\nname = 'stable-name'\n",
            "x.py": "print(1)\n",
        },
    )
    scan = FileInventory(SecurityBoundary(project)).scan()
    first = project_logical_id(scan)
    assert first.startswith("PRJ-")
    second = project_logical_id(scan)
    assert first == second
    assert "D:\\" not in first and "C:\\" not in first


def test_inventory_structure_and_no_absolute_paths(tmp_path: Path) -> None:
    project = write_project(
        tmp_path / "p",
        {
            "pyproject.toml": "[project]\ndependencies = ['openai']\n",
            "agent.py": "import openai\n",
            "README.md": "# Agent\n",
        },
    )
    scan = FileInventory(SecurityBoundary(project)).scan()
    detections = detect_all(default_registry(), scan.files, scan.content)
    inventory = InventoryBuilder(default_registry(), root_name="p").build(scan, detections)
    assert inventory.scan_id.startswith("SCAN-")
    assert inventory.file_count == 3
    assert "python" in inventory.languages
    assert inventory.content_fingerprint
    payload = inventory.to_dict()
    assert all(
        not isinstance(value, str) or "\\" not in value
        for value in payload.values()
    )


def test_capability_graph_no_dangling_nodes(tmp_path: Path) -> None:
    project = write_project(
        tmp_path / "p",
        {
            "agent.py": (
                "from langgraph import StateGraph\n"
                "import openai\n"
                "vectorstore.similarity_search('q', top_k=3)\n"
            ),
            "mcp.json": '{"mcpServers": {}}',
        },
    )
    scan = FileInventory(SecurityBoundary(project)).scan()
    detections = detect_all(default_registry(), scan.files, scan.content)
    graph = CapabilityGraphBuilder().build("PRJ-TEST", detections)
    assert graph.nodes
    assert graph.edges
    assert graph.validate() == []


def test_capability_graph_conflict_evidence_preserved(tmp_path: Path) -> None:
    project = write_project(
        tmp_path / "p",
        {
            "a.py": "tool_call('x')\n",
        },
    )
    scan = FileInventory(SecurityBoundary(project)).scan()
    detections = detect_all(default_registry(), scan.files, scan.content)
    graph = CapabilityGraphBuilder().build("PRJ-TEST", detections)
    nodes = {node.label: node for node in graph.nodes}
    assert any(node.files for node in nodes.values())
