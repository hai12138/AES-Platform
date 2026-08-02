"""aes evaluate / aes semantic-review / aes assurance CLI commands."""

from __future__ import annotations

import json
from pathlib import Path

from typer.testing import CliRunner

from tests.fixtures.evaluation_helpers import (
    build_evaluation_harness,
    write_full_fixture_project,
)


def _std_harness(tmp_path: Path) -> Path:
    home = tmp_path / "aes-home"
    home.mkdir()
    harness = build_evaluation_harness(tmp_path, home=home)
    harness["handle"].close()
    return home


def test_evaluate_plan_approve_run_reports(tmp_path: Path, monkeypatch) -> None:
    home = _std_harness(tmp_path)
    project = write_full_fixture_project(tmp_path / "p")
    monkeypatch.setenv("AES_HOME", str(home))
    runner = CliRunner()
    from aes_cli.cli import app

    listed = runner.invoke(app, ["evaluate", "dataset", "list", "--json"])
    assert listed.exit_code == 0, listed.output
    assert json.loads(listed.output)["datasets"][0]["dataset_id"] == "DS-9001"

    inspected = runner.invoke(
        app, ["evaluate", "dataset", "inspect", "DS-9001", "--json"]
    )
    assert inspected.exit_code == 0
    assert len(json.loads(inspected.output)["cases"]) == 15

    validated = runner.invoke(
        app, ["evaluate", "dataset", "validate", "DS-9001", "--json"]
    )
    assert validated.exit_code == 0
    assert json.loads(validated.output)["valid"] is True

    planned = runner.invoke(
        app,
        [
            "evaluate", "plan", str(project),
            "--dataset", "tests/fixtures/evaluation_dataset.yaml",
            "--adapter", "fixture", "--json",
        ],
    )
    assert planned.exit_code == 0, planned.output
    plan = json.loads(planned.output)
    assert plan["plan_id"].startswith("PLAN-")
    assert plan["approval_id"].startswith("APR-")

    approved = runner.invoke(
        app, ["evaluate", "approve", plan["approval_id"], "--reason", "test", "--json"]
    )
    assert approved.exit_code == 0
    assert json.loads(approved.output)["status"] == "APPROVED"

    ran = runner.invoke(
        app,
        [
            "evaluate", "run", str(project),
            "--dataset", "tests/fixtures/evaluation_dataset.yaml",
            "--approval", plan["approval_id"],
            "--adapter", "fixture", "--semantic", "--json",
        ],
    )
    assert ran.exit_code == 0, ran.output
    run = json.loads(ran.output)
    assert run["evaluation_run_id"].startswith("EVL-")
    assert run["status"] == "COMPLETED"

    status = runner.invoke(
        app, ["evaluate", "status", run["evaluation_run_id"], "--json"]
    )
    assert status.exit_code == 0
    assert json.loads(status.output)["status"] == "COMPLETED"

    cases = runner.invoke(
        app, ["evaluate", "cases", run["evaluation_run_id"], "--json"]
    )
    assert cases.exit_code == 0
    assert len(json.loads(cases.output)["cases"]) == 15

    report = runner.invoke(
        app, ["evaluate", "report", run["evaluation_run_id"], "--format", "markdown"]
    )
    assert report.exit_code == 0
    assert "Evaluation Run" in report.output

    run2 = runner.invoke(
        app,
        [
            "evaluate", "run", str(project),
            "--dataset", "tests/fixtures/evaluation_dataset.yaml",
            "--approval", plan["approval_id"],
            "--adapter", "fixture", "--json",
        ],
    )
    run2_data = json.loads(run2.output)
    compared = runner.invoke(
        app, ["evaluate", "compare", run["evaluation_run_id"], run2_data["evaluation_run_id"], "--json"]
    )
    assert compared.exit_code == 0, compared.output

    semantic = runner.invoke(
        app, ["semantic-review", "run", run["evaluation_run_id"], "--json"]
    )
    assert semantic.exit_code == 0, semantic.output
    reviews = json.loads(semantic.output)["reviews"]
    assert reviews

    review_id = reviews[0]["review_id"]
    inspected_review = runner.invoke(
        app, ["semantic-review", "inspect", review_id, "--json"]
    )
    assert inspected_review.exit_code == 0
    assert json.loads(inspected_review.output)["review_id"] == review_id


def test_assurance_report_cli(tmp_path: Path, monkeypatch) -> None:
    home = _std_harness(tmp_path)
    project = write_full_fixture_project(tmp_path / "p")
    monkeypatch.setenv("AES_HOME", str(home))
    runner = CliRunner()
    from aes_cli.cli import app

    audit = runner.invoke(
        app,
        ["audit", str(project), "--profile", "base-agent", "--json"],
    )
    assert audit.exit_code == 0, audit.output
    audit_id = json.loads(audit.output)["audit_id"]

    planned = runner.invoke(
        app,
        [
            "evaluate", "plan", str(project),
            "--dataset", "tests/fixtures/evaluation_dataset.yaml", "--json",
        ],
    )
    plan = json.loads(planned.output)
    runner.invoke(app, ["evaluate", "approve", plan["approval_id"], "--reason", "test"])
    ran = runner.invoke(
        app,
        [
            "evaluate", "run", str(project),
            "--dataset", "tests/fixtures/evaluation_dataset.yaml",
            "--approval", plan["approval_id"], "--json",
        ],
    )
    run_id = json.loads(ran.output)["evaluation_run_id"]

    assured = runner.invoke(
        app, ["assurance", audit_id, run_id, "--format", "json"]
    )
    assert assured.exit_code == 0, assured.output
    data = json.loads(assured.output)
    assert data["audit_id"] == audit_id
    assert data["evaluation_run_id"] == run_id
