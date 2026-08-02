"""S10 cross-platform: deterministic builds and structure."""

from __future__ import annotations

from pathlib import Path

from tests.fixtures.skills_helpers import (
    SKILL_ROOT,
    WORKFLOW_ROOT,
    build_all_skills,
    build_skills_harness,
)
from aes_skills.source import load_skill_source
from aes_workflows.workflow import load_workflow


def test_workflow_count_and_structure_stable(tmp_path: Path) -> None:
    assert len(list(WORKFLOW_ROOT.glob("*.yaml"))) == 16
    assert len(list(SKILL_ROOT.glob("*.yaml"))) == 16
    for path in SKILL_ROOT.glob("*.yaml"):
        source = load_skill_source(path)
        assert source.workflow_id
        workflow = load_workflow(WORKFLOW_ROOT / f"{source.name}.yaml")
        assert workflow.workflow_id == source.workflow_id


def test_full_rebuild_deterministic_across_harnesses(tmp_path: Path) -> None:
    first = build_skills_harness(tmp_path / "a")
    first_results = build_all_skills(first)
    first_hash = first_results["skill:aes-audit-agent-project"]["artifact_hash"]
    first["handle"].close()

    second = build_skills_harness(tmp_path / "b")
    second_results = build_all_skills(second)
    second_hash = second_results["skill:aes-audit-agent-project"]["artifact_hash"]
    assert first_hash == second_hash
    second["handle"].close()
