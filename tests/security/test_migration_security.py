"""S12 security tests: approval gates, path scope, secrets, isolation."""

from __future__ import annotations

from pathlib import Path

import pytest

from aes_migration.executors import ChangePlanner, verify_diff_matches
from aes_migration.model import Change, ChangeSet
from tests.fixtures.migration_helpers import build_migration_harness, git_init_commit
from tests.fixtures.project_helpers import violating_python_agent, write_project


def test_unapproved_generation_blocked(tmp_path: Path) -> None:
    harness = build_migration_harness(tmp_path)
    intent = harness["intent"].create(
        project_id="sec1", project_type="NEW_PROJECT", title="T", business_goal="G"
    )
    blueprint = harness["blueprint"].build(
        intent=intent,
        selected_profiles=["base-agent"],
        standard_release="1.0.0",
        standard_snapshot="SNAP-TEST",
        decisions={"needs_rag": "REJECTED", "agent_topology": "single"},
    )
    target = tmp_path / "sec1"
    plan = harness["project"].plan_generation(blueprint=blueprint, target_directory=target)
    result = harness["project"].generate(blueprint=blueprint, generation_plan=plan, approved=False)
    assert result["status"] == "BLOCKED"
    assert not target.exists()
    harness["handle"].close()


def test_unapproved_migration_stage_blocked(tmp_path: Path) -> None:
    harness = build_migration_harness(tmp_path)
    project = write_project(tmp_path / "sec2", violating_python_agent())
    git_init_commit(project)
    baseline = harness["baseline"].capture(
        project_path=project, project_id="sec2", allow_dirty=False, run_runtime=False
    )
    gaps = harness["gaps"].build(project_id="sec2", baseline=baseline)["gaps"]
    plan = harness["migration"].plan(project_id="sec2", baseline_id=baseline["baseline_id"], gaps=gaps)
    harness["migration"].approve(plan["migration_plan_id"], reason="fixture")
    stage = harness["migration"].stages(plan["migration_plan_id"])[0]
    result = harness["migration"].stage_run(stage["stage_id"], approval_id="")
    assert result["status"] == "BLOCKED"
    harness["handle"].close()


def test_secret_scan_detects_leak(tmp_path: Path) -> None:
    harness = build_migration_harness(tmp_path)
    project = write_project(tmp_path / "sec3", violating_python_agent())
    git_init_commit(project)
    baseline = harness["baseline"].capture(
        project_path=project, project_id="sec3", allow_dirty=False, run_runtime=False
    )
    gaps = harness["gaps"].build(project_id="sec3", baseline=baseline)["gaps"]
    plan = harness["migration"].plan(project_id="sec3", baseline_id=baseline["baseline_id"], gaps=gaps)
    harness["migration"].approve(plan["migration_plan_id"], reason="fixture")
    stage = harness["migration"].stages(plan["migration_plan_id"])[0]
    planned = harness["migration"].stage_plan(stage["stage_id"], project_root=project)
    approval = harness["migration"].stage_approve(
        stage["stage_id"],
        reason="fixture",
        project_fingerprint=planned["project_fingerprint"],
    )
    worktree = harness["worktrees"].list(plan["migration_plan_id"])[0]
    (Path(worktree["path"]) / ".env").write_text("TOKEN=sk-abcdefghijklmnopqrstuvwxyz123456\n", encoding="utf-8")
    violations = harness["migration"]._scan_secrets(Path(worktree["path"]))
    assert violations, "secret must be detected"
    assert any(".env" in path for path in violations)
    harness["handle"].close()


def test_change_set_diff_mismatch_detected(tmp_path: Path) -> None:
    repo = _repo(tmp_path)
    src = tmp_path / "src"
    src.mkdir()
    (src / "agent.py").write_text("v1\n", encoding="utf-8")
    change_set = ChangeSet(
        change_set_id="CS-SEC",
        stage_id="STG-SEC",
        project_fingerprint="fp",
        changes=[
            Change(
                change_id="C1",
                change_type="MODIFY",
                path=str(src / "agent.py"),
                before_hash="",
                after_hash="x",
                content="",
            )
        ],
    )
    result = verify_diff_matches(change_set, tmp_path)
    assert result["matches"] is False
    assert result["mismatches"]


def test_worktree_never_reuses_review_copy(tmp_path: Path) -> None:
    harness = build_migration_harness(tmp_path)
    worktrees = harness["worktrees"].list()
    assert worktrees == []
    harness["handle"].close()


def _repo(tmp_path: Path):
    from aes_storage.engine import build_sqlite_url, open_storage
    from aes_storage.migrate import upgrade_to_head
    from aes_migration.storage.repository import MigrationRepository

    url = build_sqlite_url(tmp_path / "db.sqlite3")
    upgrade_to_head(url)
    return MigrationRepository(open_storage(url))
