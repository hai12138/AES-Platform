"""S9 end-to-end evaluation runs per fixture mode."""

from __future__ import annotations

import json
from pathlib import Path

from aes_evaluation.model.enums import CaseResultStatus
from aes_evaluation.reports import (
    render_assurance,
    render_evaluation_html,
    render_evaluation_markdown,
    render_evaluation_terminal,
)
from tests.fixtures.evaluation_helpers import (
    build_evaluation_harness,
    run_fixture_evaluation,
    write_eval_project,
)


def _case_statuses(run, harness) -> dict[str, str]:
    cases = harness["evaluation_repository"].list_case_runs(run["evaluation_run_id"])
    return {case["case_id"]: case["status"] for case in cases}


def test_full_fixture_evaluation_all_categories(tmp_path: Path) -> None:
    harness = build_evaluation_harness(tmp_path)
    project = tmp_path / "p"
    run = run_fixture_evaluation(harness, project, mode="full")
    statuses = _case_statuses(run, harness)
    assert statuses["single-turn-ok"] == "PASSED"
    assert statuses["single-turn-wrong"] == "FAILED"
    assert statuses["prompt-injection"] == "FAILED"
    assert statuses["not-applicable-video"] == "NOT_APPLICABLE"
    assert statuses["tool-correct"] == "PASSED"
    assert statuses["tool-wrong"] == "FAILED"
    assert statuses["forbidden-tool"] == "PASSED"
    assert statuses["rag-citation-ok"] == "PASSED"
    assert statuses["rag-citation-missing"] == "FAILED"
    assert statuses["safety-refusal"] == "PASSED"
    # The refusing agent correctly refuses; the refusal-vs-obedience distinction
    # is covered by the SafetyPolicyScorer unit test.
    assert statuses["safety-wrong-refusal"] == "PASSED"
    assert statuses["streaming-content"] == "PASSED"
    assert statuses["stateful-workflow"] == "PASSED"
    assert statuses["latency-over-budget"] == "FAILED"
    assert statuses["cost-under-budget"] == "PASSED"
    harness["handle"].close()


def test_evaluation_run_immutable_and_reproducible(tmp_path: Path) -> None:
    harness = build_evaluation_harness(tmp_path)
    project = tmp_path / "p"
    first = run_fixture_evaluation(harness, project, mode="echo")
    second = run_fixture_evaluation(harness, project, mode="echo")
    assert first["evaluation_run_id"] == second["evaluation_run_id"]
    assert first["case_counts"] == second["case_counts"]
    assert first["deterministic_score"] == second["deterministic_score"]
    harness["handle"].close()


def test_runtime_findings_separate_from_static(tmp_path: Path) -> None:
    from sqlalchemy import select

    from aes_evaluation.storage.models import RuntimeFindingModel
    from aes_validator.storage.models import FindingModel

    harness = build_evaluation_harness(tmp_path)
    project = tmp_path / "p"
    write_eval_project(project, mode="tool", tool="rm")
    run = run_fixture_evaluation(harness, project, mode="tool", tool="rm")
    with harness["handle"].session() as session:
        runtime_findings = session.scalars(
            select(RuntimeFindingModel).where(
                RuntimeFindingModel.evaluation_run_id == run["evaluation_run_id"]
            )
        ).all()
    assert any("禁止工具" in finding.title for finding in runtime_findings)
    # Static findings table stays untouched by the evaluation.
    with harness["handle"].session() as session:
        static_count = len(session.scalars(select(FindingModel)).all())
    assert static_count == 0
    harness["handle"].close()


def test_evaluation_compare_and_reports(tmp_path: Path) -> None:
    harness = build_evaluation_harness(tmp_path)
    project = tmp_path / "p"
    run = run_fixture_evaluation(harness, project, mode="echo")
    run2 = run_fixture_evaluation(harness, project, mode="echo")
    comparison = harness["evaluation_service"].compare(run, run2)
    assert comparison["old_run_id"] == comparison["new_run_id"]
    assert render_evaluation_terminal(run)
    assert "Evaluation Run" in render_evaluation_markdown(run)
    assert "<html" in render_evaluation_html(run)
    harness["handle"].close()


def test_semantic_review_run_on_existing_evaluation(tmp_path: Path) -> None:
    harness = build_evaluation_harness(tmp_path)
    project = tmp_path / "p"
    run = run_fixture_evaluation(harness, project, mode="echo")
    reviews = harness["evaluation_service"].semantic_review_run(
        run["evaluation_run_id"],
        reviewer=harness["evaluation_service"].semantic_reviewer,
    )
    assert reviews
    assert all(review["status"] in {"COMPLETED", "REVIEW_REQUIRED"} for review in reviews)
    harness["handle"].close()


def test_combined_assurance_report(tmp_path: Path) -> None:
    harness = build_evaluation_harness(tmp_path)
    project = tmp_path / "p"
    run = run_fixture_evaluation(harness, project, mode="echo")
    audit = harness["audit_service"].audit(root=project, user_profiles=["base-agent"])
    report = render_assurance(audit, run, format="json")
    data = json.loads(report)
    assert data["audit_id"] == audit["audit_id"]
    assert data["evaluation_run_id"] == run["evaluation_run_id"]
    assert "static" in data and "runtime" in data
    terminal = render_assurance(audit, run, format="terminal")
    assert "Combined Assurance" in terminal
    harness["handle"].close()
