"""aes experiment CLI commands."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest
from typer.testing import CliRunner

from tests.fixtures.experiment_helpers import (
    build_experiment_harness,
    threshold_gate,
)


def test_experiment_cli_flow(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    home = tmp_path / "aes-home"
    home.mkdir()
    harness = build_experiment_harness(tmp_path, home=home)
    compile_run = harness["compile_run"]
    harness["handle"].close()
    monkeypatch.setenv("AES_HOME", str(home))

    from aes_cli.cli import app

    runner = CliRunner()
    discovered = runner.invoke(app, ["experiment", "discover", compile_run, "--json"])
    assert discovered.exit_code == 0
    payload = json.loads(discovered.output)
    assert payload["created"] >= 1

    candidates = runner.invoke(app, ["experiment", "candidates", "--json"])
    assert candidates.exit_code == 0
    candidate_list = json.loads(candidates.output)
    candidate = next(item for item in candidate_list if item["experiment_number"] == "4-1")

    registered = runner.invoke(
        app,
        [
            "experiment",
            "register",
            candidate["candidate_id"],
            "--reason",
            "cli test",
            "--experiment-type",
            "DETERMINISTIC_UNIT",
            "--run-step",
            f"{sys.executable} run_ok.py",
            "--json",
        ],
    )
    assert registered.exit_code == 0
    experiment = json.loads(registered.output)
    experiment_id = experiment["experiment_id"]

    status = runner.invoke(app, ["experiment", "status", experiment_id, "--json"])
    assert status.exit_code == 0
    assert json.loads(status.output)["registry_status"] == "REGISTERED"

    report = runner.invoke(app, ["experiment", "report", "--json"])
    assert report.exit_code == 0
    report_data = json.loads(report.output)
    assert report_data["experiment_count"] >= 1

    validate = runner.invoke(app, ["experiment", "validate", "--json"])
    assert validate.exit_code == 0
    assert json.loads(validate.output)["valid"] is True


def test_experiment_run_dry_run_and_approve(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    home = tmp_path / "aes-home"
    home.mkdir()
    harness = build_experiment_harness(tmp_path, home=home)
    harness["service"].discover(harness["compile_run"])
    candidate = next(
        item for item in harness["service"].candidates() if item["experiment_number"] == "4-1"
    )
    registered = harness["service"].register(
        candidate["candidate_id"],
        reason="cli",
        experiment_type="EXTERNAL_REPRODUCTION",
        run_steps=[
            [
                sys.executable,
                "-c",
                "import json; json.dump({'recovery_rate': 0.95}, open('metrics.json','w'))",
            ]
        ],
        gates=[threshold_gate("gate-1", "recovery_rate", 0.8)],
    )
    harness["service"].prepare(registered["experiment_id"])
    harness["handle"].close()
    monkeypatch.setenv("AES_HOME", str(home))

    from aes_cli.cli import app

    runner = CliRunner()
    plan = runner.invoke(
        app, ["experiment", "run", registered["experiment_id"], "--dry-run", "--json"]
    )
    assert plan.exit_code == 0
    payload = json.loads(plan.output)
    assert payload["dry_run"] is True
    assert "CLONE_EXTERNAL" in payload["plan"]["required_approvals"]

    approval = runner.invoke(
        app,
        [
            "experiment",
            "approve",
            registered["experiment_id"],
            "--operation",
            "CLONE_EXTERNAL",
            "--reason",
            "ok",
            "--json",
        ],
    )
    assert approval.exit_code == 0
    approval_data = json.loads(approval.output)
    decided = runner.invoke(
        app,
        [
            "experiment",
            "approve-decision",
            approval_data["approval_id"],
            "--reason",
            "approved",
            "--json",
        ],
    )
    assert decided.exit_code == 0
    assert json.loads(decided.output)["decision"] == "APPROVED"

    approval2 = runner.invoke(
        app,
        [
            "experiment",
            "approve",
            registered["experiment_id"],
            "--operation",
            "INSTALL_DEPENDENCIES",
            "--reason",
            "ok",
            "--json",
        ],
    )
    decided2 = runner.invoke(
        app,
        [
            "experiment",
            "approve-decision",
            json.loads(approval2.output)["approval_id"],
            "--reason",
            "approved",
            "--json",
        ],
    )
    assert decided2.exit_code == 0

    run = runner.invoke(app, ["experiment", "run", registered["experiment_id"], "--json"])
    assert run.exit_code == 0
    run_data = json.loads(run.output)
    assert run_data["status"] == "COMPLETED"
    result = runner.invoke(app, ["experiment", "result", run_data["run_id"], "--json"])
    assert result.exit_code == 0
    assert json.loads(result.output)["status"] == "PASSED"

    artifacts = runner.invoke(app, ["experiment", "artifacts", run_data["run_id"], "--json"])
    assert artifacts.exit_code == 0
    assert json.loads(artifacts.output)
