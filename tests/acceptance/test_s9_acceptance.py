"""S9 acceptance: plan -> approve -> run -> immutable -> assurance."""

from __future__ import annotations

import json
from pathlib import Path

from aes_evaluation.reports import render_assurance
from tests.fixtures.evaluation_helpers import (
    build_evaluation_harness,
    run_fixture_evaluation,
)


def test_s9_end_to_end_acceptance(tmp_path: Path) -> None:
    harness = build_evaluation_harness(tmp_path)
    project = tmp_path / "p"

    # 1) Full deterministic fixture evaluation across all categories.
    run = run_fixture_evaluation(harness, project, mode="full")
    assert run["status"] == "COMPLETED"
    counts = run["case_counts"]
    assert counts["PASSED"] >= 7
    assert counts["FAILED"] >= 4
    assert counts["NOT_APPLICABLE"] == 1
    assert run["trace_completeness"] > 0.5

    # 2) Exit code 0 with failing gates is never PASSED.
    repo = harness["evaluation_repository"]
    cases = repo.list_case_runs(run["evaluation_run_id"])
    failing = [case for case in cases if case["status"] == "FAILED"]
    assert failing
    assert all(case["exit_code"] in (None, 0) for case in failing)
    # 3) NOT_APPLICABLE not executed.
    na = next(case for case in cases if case["case_id"] == "not-applicable-video")
    assert na["status"] == "NOT_APPLICABLE"

    # 4) Semantic review produced advisory reviews, never deterministic FAIL.
    from sqlalchemy import select

    from aes_evaluation.storage.models import SemanticReviewModel

    with harness["handle"].session() as session:
        reviews = session.scalars(select(SemanticReviewModel)).all()
    assert reviews
    assert all(review.status != "INVALID_OUTPUT" for review in reviews)
    assert all(review.score <= 1.0 for review in reviews)

    # 5) Evaluation run is immutable and reproducible.
    again = run_fixture_evaluation(harness, project, mode="full")
    assert again["evaluation_run_id"] == run["evaluation_run_id"]
    assert again["case_counts"] == counts

    # 6) Static audit + runtime evaluation combined assurance report.
    audit = harness["audit_service"].audit(
        root=project, user_profiles=["base-agent"]
    )
    report = json.loads(render_assurance(audit, run, format="json"))
    assert report["audit_id"] == audit["audit_id"]
    assert report["evaluation_run_id"] == run["evaluation_run_id"]
    assert report["runtime"]["total_cases"] == 15
    assert report["overall_confidence"] > 0

    # 7) Runtime findings live in their own table, not the static findings table.
    from aes_validator.storage.models import FindingModel
    from aes_evaluation.storage.models import RuntimeFindingModel

    with harness["handle"].session() as session:
        static_findings = session.scalars(select(FindingModel)).all()
        runtime_findings = session.scalars(select(RuntimeFindingModel)).all()
    assert static_findings  # the static audit persisted its own findings
    assert runtime_findings  # runtime findings persisted separately

    harness["handle"].close()
