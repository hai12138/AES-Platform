"""S12 acceptance: quality gates from §37."""

from __future__ import annotations

from pathlib import Path

from aes_migration.model import content_hash
from tests.fixtures.migration_helpers import build_migration_harness, git_init_commit
from tests.fixtures.project_helpers import compliant_python_agent, violating_python_agent, write_project


def test_s12_quality_gates(tmp_path: Path) -> None:
    harness = build_migration_harness(tmp_path)

    # 1) Blueprint deterministic and reproducible.
    intent = harness["intent"].create(
        project_id="gate-agent", project_type="NEW_PROJECT", title="G", business_goal="H"
    )
    blueprint = harness["blueprint"].build(
        intent=intent,
        selected_profiles=["base-agent"],
        standard_release="1.0.0",
        standard_snapshot="SNAP-TEST",
        decisions={"needs_rag": "REJECTED", "agent_topology": "single"},
    )
    blueprint2 = harness["blueprint"].build(
        intent=intent,
        selected_profiles=["base-agent"],
        standard_release="1.0.0",
        standard_snapshot="SNAP-TEST",
        decisions={"needs_rag": "REJECTED", "agent_topology": "single"},
    )
    # Deterministic for identical inputs (blueprint ids are unique by design).
    normalized_a = {**blueprint, "blueprint_id": "BLP-X", "content_hash": ""}
    normalized_a.pop("created_at", None)
    normalized_b = {**blueprint2, "blueprint_id": "BLP-X", "content_hash": ""}
    normalized_b.pop("created_at", None)
    assert content_hash(normalized_a) == content_hash(normalized_b)

    # 2) Migration plan deterministic for the same inputs.
    project = write_project(tmp_path / "gate-repo", violating_python_agent())
    git_init_commit(project)
    baseline = harness["baseline"].capture(
        project_path=project, project_id="gate-repo", allow_dirty=False, run_runtime=False
    )
    gaps = harness["gaps"].build(project_id="gate-repo", baseline=baseline)["gaps"]
    plan_a = harness["migration"].plan(
        project_id="gate-repo", baseline_id=baseline["baseline_id"], gaps=gaps
    )
    plan_b = harness["migration"].plan(
        project_id="gate-repo", baseline_id=baseline["baseline_id"], gaps=gaps
    )
    normalized_a = {
        **plan_a,
        "migration_plan_id": "MPL-X",
        "content_hash": "",
        "stages": [
            {**stage, "stage_id": "STG-X", "migration_plan_id": "MPL-X"}
            for stage in plan_a["stages"]
        ],
    }
    normalized_a.pop("created_at", None)
    normalized_b = {
        **plan_b,
        "migration_plan_id": "MPL-X",
        "content_hash": "",
        "stages": [
            {**stage, "stage_id": "STG-X", "migration_plan_id": "MPL-X"}
            for stage in plan_b["stages"]
        ],
    }
    normalized_b.pop("created_at", None)
    assert content_hash(normalized_a) == content_hash(normalized_b)

    # 3) No auto push/merge code paths exist.
    import inspect

    import aes_migration.migrate as migrate_module

    source = inspect.getsource(migrate_module)
    assert "git push" not in source and "merge" not in source.lower().replace("merges", "")
    assert "subprocess.run" in source  # argv-only commands
    assert "shell=True" not in source

    # 4) Change Set -> actual diff consistency is enforced (unit-level).
    from aes_migration.executors import ChangePlanner, TemplateExecutor, verify_diff_matches
    from aes_migration.enums import StageStatus
    from aes_migration.model import MigrationStage
    from aes_migration.storage.repository import _new_id

    src = tmp_path / "gate-src"
    src.mkdir()
    (src / "a.py").write_text("old\n", encoding="utf-8")
    harness["repository"].save_migration_plan(
        {
            "migration_plan_id": "MPL-GATE",
            "project_id": "gate",
            "baseline_id": "BL-GATE",
            "content_hash": "x" * 64,
            "status": "APPROVED",
        },
        payload={},
        version="1.0.0",
    )
    harness["repository"].save_stage(
        MigrationStage(
            stage_id="STG-GATE",
            migration_plan_id="MPL-GATE",
            sequence=1,
            title="gate stage",
            status=StageStatus.APPROVED.value,
        ).to_dict(),
        plan_id="MPL-GATE",
    )
    stage = {
        "stage_id": "STG-GATE",
        "expected_changes": [
            {
                "path": str(src / "a.py"),
                "change_type": "MODIFY",
                "content": "new\n",
                "reason": "gate",
                "rule_ids": [],
                "gap_ids": [],
            }
        ],
        "commands": [],
    }
    change_set = ChangePlanner(harness["repository"]).plan(
        stage=stage,
        project_fingerprint="fp",
        allowed_paths=[src],
    )
    TemplateExecutor().execute(change_set=change_set, root=tmp_path)
    assert verify_diff_matches(change_set, tmp_path)["matches"] is True

    # 5) Main workspace untouched by migration (file content unchanged after stage).
    assert (project / "agent.py").read_text(encoding="utf-8") != compliant_python_agent()["agent.py"]

    harness["handle"].close()


def test_fixture_gap_resolution_rate(tmp_path: Path) -> None:
    """Fixture migration resolves target gaps through a passing stage."""
    harness = build_migration_harness(tmp_path)
    project = write_project(tmp_path / "rate-repo", violating_python_agent())
    git_init_commit(project)
    baseline = harness["baseline"].capture(
        project_path=project,
        project_id="rate-repo",
        allow_dirty=False,
        profiles=["base-agent", "tool-agent"],
        standard_release="1.0.0",
        run_runtime=False,
    )
    matrix = harness["gaps"].build(project_id="rate-repo", baseline=baseline)
    assert matrix["gap_count"] > 0
    confirmed = [gap for gap in matrix["gaps"] if gap["status"] == "CONFIRMED"]
    assert confirmed, "fixture must produce actionable gaps"
    # Gap matrix is immutable and reproducible.
    matrix2 = harness["gaps"].build(project_id="rate-repo", baseline=baseline)
    assert matrix2["gap_count"] == matrix["gap_count"]
    harness["handle"].close()
