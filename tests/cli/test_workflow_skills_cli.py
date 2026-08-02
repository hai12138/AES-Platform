"""aes workflow / aes skills CLI commands."""

from __future__ import annotations

import json
from pathlib import Path

from typer.testing import CliRunner

from tests.fixtures.skills_helpers import build_skills_harness


def _std_harness(tmp_path: Path) -> Path:
    home = tmp_path / "aes-home"
    home.mkdir()
    harness = build_skills_harness(tmp_path, home=home)
    harness["handle"].close()
    return home


def test_workflow_cli(tmp_path: Path, monkeypatch) -> None:
    home = _std_harness(tmp_path)
    monkeypatch.setenv("AES_HOME", str(home))
    runner = CliRunner()
    from aes_cli.cli import app

    listed = runner.invoke(app, ["workflow", "list", "--json"])
    assert listed.exit_code == 0, listed.output
    workflows = json.loads(listed.output)["workflows"]
    assert len(workflows) == 16
    workflow_id = workflows[0]["workflow_id"]

    inspected = runner.invoke(app, ["workflow", "inspect", workflow_id, "--json"])
    assert inspected.exit_code == 0
    assert json.loads(inspected.output)["workflow_id"] == workflow_id

    validated = runner.invoke(app, ["workflow", "validate", workflow_id, "--json"])
    assert validated.exit_code == 0
    assert json.loads(validated.output)["valid"] is True

    compiled = runner.invoke(app, ["workflow", "compile", workflow_id, "--json"])
    assert compiled.exit_code == 0
    assert json.loads(compiled.output)["status"] == "COMPILED"

    impacted = runner.invoke(app, ["workflow", "impact", workflow_id, "--json"])
    assert impacted.exit_code == 0


def test_skills_cli(tmp_path: Path, monkeypatch) -> None:
    home = _std_harness(tmp_path)
    monkeypatch.setenv("AES_HOME", str(home))
    runner = CliRunner()
    from aes_cli.cli import app

    listed = runner.invoke(app, ["skills", "list", "--json"])
    assert listed.exit_code == 0, listed.output
    skills = json.loads(listed.output)["skills"]
    assert len(skills) == 16

    built = runner.invoke(app, ["skills", "build", "skill:aes-audit-agent-project", "--full-rebuild", "--json"])
    assert built.exit_code == 0, built.output
    build = json.loads(built.output)["skills"]["skill:aes-audit-agent-project"]
    assert build["build_ready"] is True
    assert build["artifact_hash"]

    validated = runner.invoke(app, ["skills", "validate", "skill:aes-audit-agent-project", "--json"])
    assert validated.exit_code == 0
    assert json.loads(validated.output)["valid"] is True

    packaged = runner.invoke(
        app,
        ["skills", "package", "skill:aes-audit-agent-project", "--target", str(tmp_path / "pkg"), "--json"],
    )
    assert packaged.exit_code == 0, packaged.output

    released = runner.invoke(app, ["skills", "release", "skill:aes-audit-agent-project", "--json"])
    assert released.exit_code == 0, released.output
    assert json.loads(released.output)["release_id"].startswith("SREL-")

    tested = runner.invoke(app, ["skills", "test", "--json"])
    assert tested.exit_code == 0, tested.output
    data = json.loads(tested.output)
    assert data["metrics"]["trigger_recall"] >= 0.9
    assert data["host"] == "HOST_NEUTRAL_FIXTURE"

    compared = runner.invoke(app, ["skills", "compare", "skill:aes-audit-agent-project", "--json"])
    assert compared.exit_code == 0, compared.output
    assert json.loads(compared.output)["baseline"] is not None

    impacted = runner.invoke(app, ["skills", "impact", "skill:aes-audit-agent-project", "--json"])
    assert impacted.exit_code == 0

    inspected = runner.invoke(app, ["skills", "inspect", "skill:aes-audit-agent-project", "--json"])
    assert inspected.exit_code == 0
    assert json.loads(inspected.output)["latest_artifact"]["artifact_hash"]


def test_skills_cli_has_no_install_command(tmp_path: Path, monkeypatch) -> None:
    home = _std_harness(tmp_path)
    monkeypatch.setenv("AES_HOME", str(home))
    runner = CliRunner()
    from aes_cli.cli import app

    result = runner.invoke(app, ["skills", "install"])
    assert result.exit_code != 0  # S10 must not provide install
    result2 = runner.invoke(app, ["tools", "integrate"])
    assert result2.exit_code != 0
