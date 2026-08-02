"""S10 integration: workflow lifecycle, skill build/release/eval."""

from __future__ import annotations

import json
from pathlib import Path

from aes_workflows.model.enums import WorkflowStatus
from tests.fixtures.skills_helpers import build_all_skills, build_skills_harness


def test_workflow_lifecycle_and_compile(tmp_path: Path) -> None:
    harness = build_skills_harness(tmp_path)
    service = harness["workflow_service"]
    assert len(service.list()) == 16
    workflow = service.list()[0]
    validation = service.validate(workflow["workflow_id"])
    assert validation["valid"] is True
    compiled = service.compile(workflow["workflow_id"])
    assert compiled["status"] == "COMPILED"
    assert compiled["completion_gates"]
    accepted = service.accept(workflow["workflow_id"], reason="fixture")
    assert accepted["status"] == "ACCEPTED"
    record = harness["workflow_repository"].get_workflow(workflow["workflow_id"])
    assert record["status"] == "ACCEPTED"
    harness["handle"].close()


def test_workflow_deprecate_and_impact(tmp_path: Path) -> None:
    harness = build_skills_harness(tmp_path)
    service = harness["workflow_service"]
    workflow = service.list()[0]
    service.deprecate(workflow["workflow_id"], reason="fixture")
    record = harness["workflow_repository"].get_workflow(workflow["workflow_id"])
    assert record["status"] == "DEPRECATED"
    impact = service.impact(workflow["workflow_id"])
    assert impact["workflow_id"] == workflow["workflow_id"]
    harness["handle"].close()


def test_all_skills_build_ready_and_reproducible(tmp_path: Path) -> None:
    harness = build_skills_harness(tmp_path)
    results = build_all_skills(harness)
    assert len(results) == 16
    for skill_id, build in results.items():
        assert build["build_ready"] is True, f"{skill_id}: {build['lint']}"
        assert build["artifact_hash"]
    # Incremental rebuild reuses unchanged files and stays identical.
    audit = harness["skill_service"].build("skill:aes-audit-agent-project", incremental=True)
    full = harness["skill_service"].build("skill:aes-audit-agent-project", full_rebuild=True)
    assert audit["artifact_hash"] == full["artifact_hash"]
    harness["handle"].close()


def test_skill_release_and_impact(tmp_path: Path) -> None:
    harness = build_skills_harness(tmp_path)
    build_all_skills(harness)
    service = harness["skill_service"]
    release = service.release("skill:aes-audit-agent-project")
    assert release["release_id"].startswith("SREL-")
    assert release["artifact_hash"]
    impact = service.impact("skill:aes-audit-agent-project", change_type="rule-deprecated")
    assert impact["report_id"].startswith("SIMP-")
    harness["handle"].close()


def test_skill_package(tmp_path: Path) -> None:
    harness = build_skills_harness(tmp_path)
    build_all_skills(harness)
    packaged = harness["skill_service"].package(
        "skill:aes-init-agent-project", target=tmp_path / "pkg"
    )
    assert (tmp_path / "pkg" / "SKILL.md").exists()
    assert (tmp_path / "pkg" / "checksums.json").exists()
    assert packaged["file_count"] >= 5
    harness["handle"].close()


def test_skill_eval_metrics_and_baseline(tmp_path: Path) -> None:
    harness = build_skills_harness(tmp_path)
    build_all_skills(harness)
    result = harness["skill_service"].test()
    metrics = result["metrics"]
    assert metrics["trigger_recall"] >= 0.9
    assert metrics["false_activation_rate"] <= 0.1
    assert metrics["trigger_precision"] >= 0.9
    assert metrics["completion_gate_accuracy"] >= 0.9
    assert result["host"] == "HOST_NEUTRAL_FIXTURE"
    assert result.get("baseline_improvement") is not None
    assert result["baseline_improvement"] > 0
    harness["handle"].close()


def test_skill_compare_and_diff(tmp_path: Path) -> None:
    harness = build_skills_harness(tmp_path)
    build_all_skills(harness)
    service = harness["skill_service"]
    comparison = service.compare("skill:aes-audit-agent-project")
    assert comparison["with_skill"]
    assert comparison["baseline"] is not None
    diff = service.diff(
        "skill:aes-audit-agent-project", "old-build", "new-build"
    )
    assert diff["skill_id"] == "skill:aes-audit-agent-project"
    harness["handle"].close()


def test_skill_traceability_through_dependencies(tmp_path: Path) -> None:
    harness = build_skills_harness(tmp_path)
    source = harness["skill_repository"].get_source("skill:aes-audit-agent-project")
    workflow = harness["workflow_repository"].get_workflow(source["workflow_id"])
    assert workflow is not None
    assert source["standard_dependencies"]
    # Workflow -> rules -> (knowledge atoms are declared per workflow).
    assert workflow["workflow_id"] == "WF-AES-AUDIT-PROJECT"
    assert "AES-600-001" in workflow["standard_dependencies"]
    harness["handle"].close()


def test_build_failure_does_not_publish_ready(tmp_path: Path) -> None:
    harness = build_skills_harness(tmp_path)
    # A skill bound to a missing workflow cannot compile.
    from dataclasses import replace

    from aes_skills.source import load_skill_source
    from aes_skills.errors import SkillValidationError

    source = load_skill_source(harness["skill_root"] / "aes-audit-agent-project.yaml")
    broken = replace(source, version="2.0.0", workflow_id="WF-NOT-EXISTS")
    harness["skill_service"].repository.upsert_source(broken)
    try:
        harness["skill_service"].build("skill:aes-audit-agent-project")
        raise AssertionError("expected build failure")
    except SkillValidationError:
        pass
    harness["handle"].close()
