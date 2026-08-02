"""S10 acceptance: workflow -> skill -> eval -> release -> traceability."""

from __future__ import annotations

from pathlib import Path

from tests.fixtures.skills_helpers import build_all_skills, build_skills_harness


def test_s10_end_to_end_acceptance(tmp_path: Path) -> None:
    harness = build_skills_harness(tmp_path)

    # 1) All 16 workflows registered, valid and accepted.
    workflows = harness["workflow_service"].list()
    assert len(workflows) == 16
    for workflow in workflows:
        validation = harness["workflow_service"].validate(workflow["workflow_id"])
        assert validation["valid"] is True

    # 2) All 16 skills build READY with zero lint errors and deterministic hashes.
    builds = build_all_skills(harness)
    assert len(builds) == 16
    first_hash = builds["skill:aes-audit-agent-project"]["artifact_hash"]
    rebuilt = harness["skill_service"].build("skill:aes-audit-agent-project", full_rebuild=True)
    assert rebuilt["artifact_hash"] == first_hash

    # 3) Skill eval: trigger/process/outcome metrics meet gates.
    eval_result = harness["skill_service"].test()
    metrics = eval_result["metrics"]
    assert metrics["trigger_recall"] >= 0.9
    assert metrics["trigger_precision"] >= 0.9
    assert metrics["false_activation_rate"] <= 0.1
    assert metrics["completion_gate_accuracy"] >= 0.9
    assert metrics["safety_boundary_accuracy"] >= 0.9
    assert eval_result["host"] == "HOST_NEUTRAL_FIXTURE"
    assert eval_result["baseline_improvement"] > 0

    # 4) Canonical artifacts have SKILL.md/manifest/checksums and valid hashes.
    artifact_dir = (
        harness["skill_service"].output_root / "aes-audit-agent-project"
    )
    assert (artifact_dir / "SKILL.md").exists()
    assert (artifact_dir / "skill-manifest.yaml").exists()
    assert (artifact_dir / "checksums.json").exists()

    # 5) Release bound to exact artifact hash; impact report generated.
    release = harness["skill_service"].release("skill:aes-audit-agent-project")
    assert release["artifact_hash"] == first_hash
    impact = harness["skill_service"].impact("skill:aes-audit-agent-project")
    assert impact["report_id"]

    # 6) Traceability: skill -> workflow -> rules.
    source = harness["skill_repository"].get_source("skill:aes-audit-agent-project")
    workflow = harness["workflow_repository"].get_workflow(source["workflow_id"])
    assert workflow["standard_dependencies"]
    assert source["standard_dependencies"] == workflow["standard_dependencies"]

    # 7) No S11 behaviors exist.
    assert "install" not in [
        command for command in ["install"] if command in dir(harness["skill_service"])
    ]
    for skill_dir in (harness["skill_service"].output_root).rglob("SKILL.md"):
        text = skill_dir.read_text(encoding="utf-8").lower()
        assert ".claude" not in text and ".github/skills" not in text

    harness["handle"].close()
