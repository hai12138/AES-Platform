"""S8 profile recommendation tests."""

from __future__ import annotations

from pathlib import Path

from aes_inspector.detectors import default_registry, detect_all
from aes_inspector.model.enums import ProfileRecommendationStatus
from aes_inspector.profiles import ProfileRecommender
from aes_inspector.scan.boundary import SecurityBoundary
from aes_inspector.scan.inventory import FileInventory
from tests.fixtures.project_helpers import write_project


def _recommend(tmp_path: Path, files: dict[str, str]):
    project = write_project(tmp_path / "p", files)
    scan = FileInventory(SecurityBoundary(project)).scan()
    detections = detect_all(default_registry(), scan.files, scan.content)
    return ProfileRecommender().recommend(detections)


def test_base_agent_always_required(tmp_path: Path) -> None:
    recommendations = _recommend(tmp_path, {"README.md": "# X\n"})
    base = next(r for r in recommendations if r.profile_id == "base-agent")
    assert base.recommendation == ProfileRecommendationStatus.REQUIRED


def test_tool_agent_required_for_http_tool_calls(tmp_path: Path) -> None:
    recommendations = _recommend(
        tmp_path,
        {
            "agent.py": (
                "def lookup(q):\n"
                "    return requests.get('https://x', timeout=5)\n"
            )
        },
    )
    tool = next(r for r in recommendations if r.profile_id == "tool-agent")
    assert tool.recommendation in {
        ProfileRecommendationStatus.REQUIRED,
        ProfileRecommendationStatus.RECOMMENDED,
    }


def test_high_risk_for_unapproved_writes(tmp_path: Path) -> None:
    recommendations = _recommend(
        tmp_path,
        {"agent.py": "import os\nos.remove('/tmp/x')\n"},
    )
    high_risk = next(r for r in recommendations if r.profile_id == "high-risk-agent")
    assert high_risk.recommendation == ProfileRecommendationStatus.REQUIRED
    assert "security:approval_gate" in high_risk.missing_evidence


def test_multi_agent_requires_orchestration_evidence(tmp_path: Path) -> None:
    recommendations = _recommend(
        tmp_path,
        {
            "agents.py": (
                "agent_a = create_agent('a')\n"
                "agent_b = create_agent('b')\n"
                "team = Team([agent_a, agent_b])\n"
            )
        },
    )
    multi = [r for r in recommendations if r.profile_id == "multi-agent"]
    assert multi and multi[0].recommendation in {
        ProfileRecommendationStatus.RECOMMENDED,
        ProfileRecommendationStatus.POSSIBLE,
    }


def test_rag_recommendation_requires_pipeline(tmp_path: Path) -> None:
    recommendations = _recommend(
        tmp_path,
        {"pyproject.toml": "[project]\ndependencies = ['chromadb']\n"},
    )
    rag = [r for r in recommendations if r.profile_id == "rag-agent"]
    assert not rag or rag[0].recommendation != ProfileRecommendationStatus.REQUIRED
