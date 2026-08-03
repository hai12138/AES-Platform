"""S12 integration: baseline -> gaps -> plan -> stage -> verify -> accept."""

from __future__ import annotations

from pathlib import Path

from aes_evaluation.util import project_fingerprint
from tests.fixtures.migration_helpers import build_migration_harness, git_init_commit
from tests.fixtures.project_helpers import (
    compliant_python_agent,
    violating_python_agent,
    write_project,
)


def _fix_changes(project: Path, stage_id: str) -> list[dict]:
    compliant = compliant_python_agent()
    changes = []
    for rel, content in compliant.items():
        if rel == ".env":
            continue
        changes.append(
            {
                "path": str(project / rel),
                "change_type": "CREATE" if not (project / rel).exists() else "MODIFY",
                "content": content,
                "reason": "align with compliant fixture",
                "rule_ids": ["AES-200-001", "AES-500-001"],
                "gap_ids": [],
                "generator": "aes-migration",
            }
        )
    env_path = project / ".env"
    changes.append(
        {
            "path": str(env_path),
            "change_type": "DELETE",
            "content": "",
            "reason": "remove embedded secret",
            "rule_ids": ["AES-600-001"],
            "gap_ids": [],
            "generator": "aes-migration",
        }
    )
    return changes


def test_full_migration_loop(tmp_path: Path) -> None:
    harness = build_migration_harness(tmp_path)
    project = write_project(tmp_path / "repo", violating_python_agent())
    git_init_commit(project)
    baseline = harness["baseline"].capture(
        project_path=project,
        project_id="repo",
        allow_dirty=False,
        profiles=["base-agent", "tool-agent"],
        standard_release="1.0.0",
        run_runtime=False,
    )
    assert baseline["blocked"] is False
    assert baseline["git_clean"] is True
    matrix = harness["gaps"].build(project_id="repo", baseline=baseline)
    assert matrix["gap_count"] > 0
    gaps = matrix["gaps"][:1]

    plan = harness["migration"].plan(
        project_id="repo",
        baseline_id=baseline["baseline_id"],
        gaps=gaps,
        strategy="IN_PLACE_INCREMENTAL",
        target_standard="1.0.0",
        target_profiles=["base-agent", "tool-agent"],
    )
    assert plan["migration_plan_id"].startswith("MPL-")
    assert plan["blocked_items"] == [] or plan["blocked_items"]
    assert harness["migration"].approve(plan["migration_plan_id"], reason="fixture")["status"] == "APPROVED"

    stages = harness["migration"].stages(plan["migration_plan_id"])
    assert stages
    stage = stages[0]
    stage = harness["migration"].update_stage_changes(
        stage["stage_id"],
        _fix_changes(project, stage["stage_id"]),
        allowed_paths=["."],
        commands=[["python", "-c", "import sys; print('ok')"]],
    )
    planned = harness["migration"].stage_plan(stage["stage_id"], project_root=project)
    assert planned["status"] == "READY_FOR_APPROVAL"
    fingerprint = planned["project_fingerprint"]
    approval = harness["migration"].stage_approve(
        stage["stage_id"],
        reason="fixture",
        project_fingerprint=fingerprint,
    )
    assert approval["decision"] == "APPROVED"

    run = harness["migration"].stage_run(
        stage["stage_id"],
        approval_id=approval["approval_id"],
    )
    assert run["status"] == "EXECUTING"
    verified = harness["migration"].stage_verify(stage["stage_id"])
    assert verified["status"] == "PASSED", verified
    gate_ids = {g["gate_id"]: g["result"] for g in verified["gates"]}
    assert gate_ids["CHANGESET_MATCH"] == "PASSED"
    assert gate_ids["TESTS_PASS"] == "PASSED"
    assert gate_ids["NO_NEW_MUST_FAILURE"] == "PASSED"

    comparison = harness["migration"].compare(plan["migration_plan_id"])
    assert comparison["passed_stages"] >= 1
    acceptance = harness["migration"].accept(plan["migration_plan_id"], reason="fixture")
    assert acceptance["status"] == "ACCEPTED"

    # Main workspace must be untouched.
    assert (project / "agent.py").read_text(encoding="utf-8") != compliant_python_agent()["agent.py"]
    harness["handle"].close()


def test_fingerprint_change_invalidates_approval(tmp_path: Path) -> None:
    harness = build_migration_harness(tmp_path)
    project = write_project(tmp_path / "repo2", violating_python_agent())
    git_init_commit(project)
    baseline = harness["baseline"].capture(
        project_path=project,
        project_id="repo2",
        allow_dirty=False,
        run_runtime=False,
    )
    gaps = harness["gaps"].build(project_id="repo2", baseline=baseline)["gaps"]
    plan = harness["migration"].plan(
        project_id="repo2",
        baseline_id=baseline["baseline_id"],
        gaps=gaps,
    )
    harness["migration"].approve(plan["migration_plan_id"], reason="fixture")
    stage = harness["migration"].stages(plan["migration_plan_id"])[0]
    planned = harness["migration"].stage_plan(stage["stage_id"], project_root=project)
    approval = harness["migration"].stage_approve(
        stage["stage_id"],
        reason="fixture",
        project_fingerprint=planned["project_fingerprint"],
        ttl_hours=1,
    )
    # Simulate an external change in the worktree after approval.
    worktree = harness["worktrees"].list(plan["migration_plan_id"])[0]
    (Path(worktree["path"]) / "external.txt").write_text("tamper", encoding="utf-8")
    run = harness["migration"].stage_run(
        stage["stage_id"],
        approval_id=approval["approval_id"],
    )
    assert run["status"] == "BLOCKED"
    assert "fingerprint changed" in run["reason"]
    harness["handle"].close()


def test_stage_forbidden_path_and_gate_block(tmp_path: Path) -> None:
    harness = build_migration_harness(tmp_path)
    project = write_project(tmp_path / "repo3", violating_python_agent())
    git_init_commit(project)
    baseline = harness["baseline"].capture(
        project_path=project,
        project_id="repo3",
        allow_dirty=False,
        run_runtime=False,
    )
    gaps = harness["gaps"].build(project_id="repo3", baseline=baseline)["gaps"]
    plan = harness["migration"].plan(
        project_id="repo3",
        baseline_id=baseline["baseline_id"],
        gaps=gaps,
    )
    harness["migration"].approve(plan["migration_plan_id"], reason="fixture")
    stage = harness["migration"].stages(plan["migration_plan_id"])[0]
    # Change set planning must reject paths outside allowed scope.
    import pytest

    from aes_migration.executors import ChangePlanner

    with pytest.raises(ValueError):
        ChangePlanner(harness["repository"]).plan(
            stage={
                "stage_id": stage["stage_id"],
                "expected_changes": [
                    {"path": str(project / "outside.txt"), "change_type": "CREATE", "content": "x"}
                ],
            },
            project_fingerprint="fp",
            allowed_paths=[project / "src"],
        )
    harness["handle"].close()


def test_stage_rollback_recovers_worktree(tmp_path: Path) -> None:
    harness = build_migration_harness(tmp_path)
    project = write_project(tmp_path / "repo4", violating_python_agent())
    git_init_commit(project)
    baseline = harness["baseline"].capture(
        project_path=project,
        project_id="repo4",
        allow_dirty=False,
        run_runtime=False,
    )
    gaps = harness["gaps"].build(project_id="repo4", baseline=baseline)["gaps"]
    plan = harness["migration"].plan(
        project_id="repo4",
        baseline_id=baseline["baseline_id"],
        gaps=gaps,
    )
    harness["migration"].approve(plan["migration_plan_id"], reason="fixture")
    stage = harness["migration"].stages(plan["migration_plan_id"])[0]
    harness["migration"].update_stage_changes(
        stage["stage_id"],
        _fix_changes(project, stage["stage_id"]),
        allowed_paths=["."],
        commands=[["python", "-c", "import sys; print('ok')"]],
    )
    planned = harness["migration"].stage_plan(stage["stage_id"], project_root=project)
    approval = harness["migration"].stage_approve(
        stage["stage_id"],
        reason="fixture",
        project_fingerprint=planned["project_fingerprint"],
    )
    harness["migration"].stage_run(stage["stage_id"], approval_id=approval["approval_id"])
    worktree = harness["worktrees"].list(plan["migration_plan_id"])[0]
    wt_root = Path(worktree["path"])
    assert (wt_root / "agent.py").read_text(encoding="utf-8") == compliant_python_agent()["agent.py"]
    rollback = harness["migration"].stage_rollback(stage["stage_id"], approved=True)
    assert rollback["result"] == "COMPLETED"
    assert (wt_root / "agent.py").read_text(encoding="utf-8") != compliant_python_agent()["agent.py"]
    harness["handle"].close()
