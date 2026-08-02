"""aes project / aes validate / aes audit CLI commands."""

from __future__ import annotations

import json
from pathlib import Path

from typer.testing import CliRunner

from tests.fixtures.project_helpers import (
    build_audit_harness,
    violating_python_agent,
    write_project,
)


def _harness_with_std(tmp_path: Path, home: Path) -> None:
    harness = build_audit_harness(tmp_path, home=home)
    harness["handle"].close()


def test_project_init_and_inspect(tmp_path: Path, monkeypatch) -> None:
    home = tmp_path / "aes-home"
    home.mkdir()
    _harness_with_std(tmp_path, home)
    project = write_project(tmp_path / "p", {"README.md": "# Agent\n", "agent.py": "x=1\n"})
    monkeypatch.setenv("AES_HOME", str(home))
    runner = CliRunner()
    from aes_cli.cli import app

    init = runner.invoke(app, ["project", "init", str(project), "--profile", "base-agent", "--json"])
    assert init.exit_code == 0, init.output
    assert (project / ".aes" / "project.yaml").exists()

    inspected = runner.invoke(app, ["project", "inspect", str(project), "--json"])
    assert inspected.exit_code == 0, inspected.output
    data = json.loads(inspected.output)
    assert data["project_id"].startswith("PRJ-")
    assert data["status"] == "COMPLETED"

    inventory = runner.invoke(app, ["project", "inventory", data["project_id"], "--json"])
    assert inventory.exit_code == 0
    assert json.loads(inventory.output)["project_id"] == data["project_id"]

    profiles = runner.invoke(app, ["project", "profiles", data["project_id"], "--json"])
    assert profiles.exit_code == 0
    profile_ids = {item["profile_id"] for item in json.loads(profiles.output)["recommendations"]}
    assert "base-agent" in profile_ids

    status = runner.invoke(app, ["project", "status", data["project_id"], "--json"])
    assert status.exit_code == 0
    assert json.loads(status.output)["project_id"] == data["project_id"]


def test_validate_all_report_formats(tmp_path: Path, monkeypatch) -> None:
    home = tmp_path / "aes-home"
    home.mkdir()
    _harness_with_std(tmp_path, home)
    project = write_project(tmp_path / "p", violating_python_agent())
    monkeypatch.setenv("AES_HOME", str(home))
    runner = CliRunner()
    from aes_cli.cli import app

    for report_format in ("terminal", "json", "markdown", "html", "sarif"):
        result = runner.invoke(
            app,
            [
                "validate", str(project),
                "--profile", "base-agent",
                "--profile", "tool-agent",
                "--format", report_format,
            ],
        )
        assert result.exit_code == 0, f"{report_format}: {result.output[:200]}"
        output = result.output
        if report_format == "json":
            data = json.loads(output)
            assert data["score"]["overall_status"] == "FAILED"
        if report_format == "sarif":
            data = json.loads(output)
            assert data["version"] == "2.1.0"


def test_audit_inspect_compare_report(tmp_path: Path, monkeypatch) -> None:
    home = tmp_path / "aes-home"
    home.mkdir()
    _harness_with_std(tmp_path, home)
    project = write_project(tmp_path / "p", violating_python_agent())
    monkeypatch.setenv("AES_HOME", str(home))
    runner = CliRunner()
    from aes_cli.cli import app

    first = runner.invoke(
        app, ["audit", str(project), "--profile", "base-agent", "--profile", "tool-agent", "--json"]
    )
    assert first.exit_code == 0, first.output
    first_id = json.loads(first.output)["audit_id"]

    (project / "agent.py").write_text(
        "import requests\nwhile True:\n    break\n", encoding="utf-8"
    )
    second = runner.invoke(
        app, ["audit", str(project), "--profile", "base-agent", "--profile", "tool-agent", "--json"]
    )
    second_id = json.loads(second.output)["audit_id"]

    inspected = runner.invoke(app, ["audit", "inspect", first_id, "--json"])
    assert inspected.exit_code == 0
    assert json.loads(inspected.output)["audit_id"] == first_id

    compared = runner.invoke(app, ["audit", "compare", first_id, second_id, "--json"])
    assert compared.exit_code == 0, compared.output
    comparison = json.loads(compared.output)
    assert comparison["old_audit_id"] == first_id
    assert comparison["new_audit_id"] == second_id

    reported = runner.invoke(app, ["audit", "report", first_id, "--format", "markdown"])
    assert reported.exit_code == 0
    assert "## Findings" in reported.output


def test_project_lock_writes_lock_file(tmp_path: Path, monkeypatch) -> None:
    home = tmp_path / "aes-home"
    home.mkdir()
    _harness_with_std(tmp_path, home)
    project = write_project(tmp_path / "p", {"README.md": "# X\n"})
    monkeypatch.setenv("AES_HOME", str(home))
    runner = CliRunner()
    from aes_cli.cli import app

    locked = runner.invoke(app, ["project", "lock", str(project), "--standard", "1.0.0", "--json"])
    assert locked.exit_code == 0, locked.output
    assert (project / ".aes" / "aes.lock").exists()

    dry = runner.invoke(app, ["project", "lock", str(project), "--standard", "1.0.0", "--dry-run", "--json"])
    assert dry.exit_code == 0
    assert json.loads(dry.output)["dry_run"] is True
