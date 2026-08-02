"""aes standard / aes profile / aes exception CLI commands."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from typer.testing import CliRunner

from tests.fixtures.standards_helpers import build_standards_harness


def test_standards_cli_flow(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    home = tmp_path / "aes-home"
    home.mkdir()
    harness = build_standards_harness(tmp_path, home=home, run_experiment=True)
    harness["handle"].close()
    monkeypatch.setenv("AES_HOME", str(home))

    from aes_cli.cli import app

    runner = CliRunner()
    compiled = runner.invoke(app, ["standard", "compile", "--json"])
    assert compiled.exit_code == 0
    assert json.loads(compiled.output)["status"] == "COMPLETED"

    candidates = runner.invoke(app, ["standard", "candidates", "--json"])
    assert candidates.exit_code == 0
    candidate_list = json.loads(candidates.output)
    assert candidate_list
    candidate_id = candidate_list[0]["candidate_id"]

    reviewed = runner.invoke(
        app,
        [
            "standard", "review", candidate_id,
            "--decision", "ACCEPT", "--reason", "cli test", "--json",
        ],
    )
    assert reviewed.exit_code == 0

    validate = runner.invoke(app, ["standard", "validate", "--json"])
    assert validate.exit_code == 0
    assert "valid" in json.loads(validate.output)

    profiles = runner.invoke(app, ["profile", "list", "--json"])
    assert profiles.exit_code == 0
    assert json.loads(profiles.output) == []


def test_profile_and_exception_cli(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    home = tmp_path / "aes-home"
    home.mkdir()
    harness = build_standards_harness(tmp_path, home=home, run_experiment=False)
    harness["standards_service"].seed_from_directory(
        Path(__file__).resolve().parents[2] / "standards"
    )
    harness["handle"].close()
    monkeypatch.setenv("AES_HOME", str(home))

    from aes_cli.cli import app

    runner = CliRunner()
    profiles = runner.invoke(app, ["profile", "list", "--json"])
    assert profiles.exit_code == 0
    assert len(json.loads(profiles.output)) == 10

    resolved = runner.invoke(
        app, ["profile", "resolve", "base-agent", "tool-agent", "--json"]
    )
    assert resolved.exit_code == 0
    assert "AES-500-001" in json.loads(resolved.output)["rules"]

    requested = runner.invoke(
        app,
        [
            "exception", "request", "AES-700-001",
            "--scope", "cli", "--reason", "cli test", "--json",
        ],
    )
    assert requested.exit_code == 0
    exception_id = json.loads(requested.output)["exception_id"]

    listed = runner.invoke(app, ["exception", "list", "--json"])
    assert listed.exit_code == 0
    assert any(item["exception_id"] == exception_id for item in json.loads(listed.output))
