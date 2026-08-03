"""S12 integration: existing project baseline and gap matrix."""

from __future__ import annotations

from pathlib import Path

from tests.fixtures.migration_helpers import build_migration_harness, git_init_commit
from tests.fixtures.project_helpers import violating_python_agent, write_project


def test_baseline_dirty_workspace_blocked(tmp_path: Path) -> None:
    harness = build_migration_harness(tmp_path)
    project = write_project(tmp_path / "dirty", violating_python_agent())
    git_init_commit(project)
    (project / "uncommitted.txt").write_text("dirty", encoding="utf-8")
    baseline = harness["baseline"].capture(
        project_path=project,
        project_id="dirty",
        allow_dirty=False,
    )
    assert baseline["blocked"] is True
    assert baseline["reason"] == "workspace is not clean"
    assert any("uncommitted.txt" in line for line in baseline["dirty_files"])
    harness["handle"].close()


def test_baseline_and_gap_matrix(tmp_path: Path) -> None:
    harness = build_migration_harness(tmp_path)
    project = write_project(tmp_path / "violating", violating_python_agent())
    baseline = harness["baseline"].capture(
        project_path=project,
        project_id="violating",
        allow_dirty=True,
        profiles=["base-agent", "tool-agent"],
        standard_release="1.0.0",
    )
    assert baseline["blocked"] is False
    assert baseline["project_fingerprint"]
    assert baseline["audit_id"]
    matrix = harness["gaps"].build(project_id="violating", baseline=baseline)
    assert matrix["gap_count"] > 0
    assert matrix["immutable"] is True
    gaps = harness["repository"].list_gaps("violating")
    assert gaps
    gap_ids = [gap["gap_id"] for gap in gaps]
    assert len(gap_ids) == len(set(gap_ids)), "gaps must be deduplicated"
    for gap in gaps:
        assert gap["rule_id"]
        assert gap["baseline_id"] == baseline["baseline_id"]
    harness["handle"].close()


def test_gap_exemption_marks_exempted(tmp_path: Path) -> None:
    harness = build_migration_harness(tmp_path)
    project = write_project(tmp_path / "exempt", violating_python_agent())
    baseline = harness["baseline"].capture(
        project_path=project,
        project_id="exempt",
        allow_dirty=True,
    )
    matrix = harness["gaps"].build(
        project_id="exempt",
        baseline=baseline,
        exemptions=[{"rule_id": "AES-100-001"}],
    )
    exempt = [gap for gap in matrix["gaps"] if gap["rule_id"] == "AES-100-001"]
    assert exempt and exempt[0]["status"] == "EXEMPTED"
    harness["handle"].close()


def test_baseline_runtime_evaluation(tmp_path: Path) -> None:
    harness = build_migration_harness(tmp_path)
    project = write_project(tmp_path / "eval", violating_python_agent())
    baseline = harness["baseline"].capture(
        project_path=project,
        project_id="eval",
        allow_dirty=True,
        run_runtime=True,
    )
    assert baseline["evaluation_run_id"]
    assurance = harness["baseline"].combined_assurance(baseline)
    assert assurance["baseline_id"] == baseline["baseline_id"]
    harness["handle"].close()
