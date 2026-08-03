"""S12 integration: new project intent -> blueprint -> generate -> accept."""

from __future__ import annotations

from pathlib import Path

from tests.fixtures.migration_helpers import build_migration_harness


def test_new_project_generation_flow(tmp_path: Path) -> None:
    harness = build_migration_harness(tmp_path)
    intent = harness["intent"].create(
        project_id="demo-agent",
        project_type="NEW_PROJECT",
        title="Demo Agent",
        business_goal="Build a simple conversational agent",
        preferred_languages=["python"],
    )
    assert harness["intent"].accept(intent["intent_id"])["status"] == "ACCEPTED"
    decisions = {
        item["dimension"]: item["decision"]
        for item in harness["intent"].requirement_decisions(intent)
    }
    blueprint = harness["blueprint"].build(
        intent=intent,
        selected_profiles=["base-agent"],
        standard_release="1.0.0",
        standard_snapshot="SNAP-TEST",
        decisions=decisions,
    )
    validation = harness["blueprint"].validate(blueprint)
    assert validation["valid"] is True
    assert harness["blueprint"].accept(blueprint["blueprint_id"])["status"] == "ACCEPTED"

    target = tmp_path / "generated"
    plan = harness["project"].plan_generation(
        blueprint=blueprint,
        target_directory=target,
    )
    assert plan["blocked"] is False
    assert plan["file_count"] >= 7

    blocked = harness["project"].generate(
        blueprint=blueprint,
        generation_plan=plan,
        approved=False,
    )
    assert blocked["status"] == "BLOCKED"

    result = harness["project"].generate(
        blueprint=blueprint,
        generation_plan=plan,
        approved=True,
        lock_service=harness["lock"],
        audit_service=harness["audit"],
    )
    assert result["generated"] is True
    assert (target / "README.md").exists()
    assert (target / ".aes" / "project.yaml").exists()
    assert (target / ".aes" / "aes.lock").exists()
    assert (target / "src" / "agent.py").exists()
    assert "demo-agent" in (target / ".aes" / "project.yaml").read_text(encoding="utf-8")

    accepted = harness["project"].accept_new_project(
        acceptance_id=result["acceptance_id"],
        project_root=target,
        static_audit_ok=True,
        runtime_ok=True,
        release_gate="ALLOW",
        reason="fixture acceptance",
    )
    assert accepted["status"] == "ACCEPTED"
    harness["handle"].close()


def test_new_project_non_empty_dir_blocked_and_dry_run(tmp_path: Path) -> None:
    harness = build_migration_harness(tmp_path)
    intent = harness["intent"].create(
        project_id="occupied", project_type="NEW_PROJECT", title="T", business_goal="G"
    )
    blueprint = harness["blueprint"].build(
        intent=intent,
        selected_profiles=["base-agent"],
        standard_release="1.0.0",
        standard_snapshot="SNAP-TEST",
        decisions={"needs_rag": "REJECTED", "agent_topology": "single"},
    )
    target = tmp_path / "occupied"
    target.mkdir()
    (target / "user.txt").write_text("keep me", encoding="utf-8")
    plan = harness["project"].plan_generation(blueprint=blueprint, target_directory=target)
    assert plan["blocked"] is True
    assert (target / "user.txt").read_text(encoding="utf-8") == "keep me"
    dry_plan = harness["project"].plan_generation(
        blueprint=blueprint,
        target_directory=tmp_path / "dry",
    )
    dry = harness["project"].generate(
        blueprint=blueprint,
        generation_plan=dry_plan,
        approved=True,
        dry_run=True,
    )
    assert dry["dry_run"] is True
    assert not (tmp_path / "dry").exists()
    harness["handle"].close()


def test_deterministic_generation(tmp_path: Path) -> None:
    harness = build_migration_harness(tmp_path)
    intent = harness["intent"].create(
        project_id="det", project_type="NEW_PROJECT", title="D", business_goal="G"
    )
    blueprint = harness["blueprint"].build(
        intent=intent,
        selected_profiles=["rag-agent"],
        standard_release="1.0.0",
        standard_snapshot="SNAP-TEST",
        decisions={"needs_rag": "CONFIRMED", "agent_topology": "single"},
    )
    first = harness["project"].plan_generation(blueprint=blueprint, target_directory=tmp_path / "a")
    second = harness["project"].plan_generation(blueprint=blueprint, target_directory=tmp_path / "b")
    assert first["files"] == second["files"]
    assert first["content_hash"] == second["content_hash"]
    harness["handle"].close()
