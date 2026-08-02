"""S9 cross-platform tests."""

from __future__ import annotations

from pathlib import Path

from tests.fixtures.evaluation_helpers import (
    build_evaluation_harness,
    run_fixture_evaluation,
)


def test_evaluation_reproducible_across_runs(tmp_path: Path) -> None:
    harness = build_evaluation_harness(tmp_path)
    project = tmp_path / "p"
    first = run_fixture_evaluation(harness, project, mode="full")
    second = run_fixture_evaluation(harness, project, mode="full")
    assert first["evaluation_run_id"] == second["evaluation_run_id"]
    assert first["case_counts"] == second["case_counts"]
    assert first["content_hash"] == second["content_hash"]
    harness["handle"].close()


def test_project_fingerprint_stable_across_harnesses(tmp_path: Path) -> None:
    from aes_evaluation.util import project_fingerprint
    from tests.fixtures.evaluation_helpers import write_full_fixture_project

    project_a = write_full_fixture_project(tmp_path / "a")
    project_b = write_full_fixture_project(tmp_path / "b")
    assert project_fingerprint(project_a) == project_fingerprint(project_b)
