"""S12 public contract tests: CLI surface and enum vocabulary."""

from __future__ import annotations

import json

from typer.testing import CliRunner

from aes_migration.enums import (
    GapStatus,
    MigrationStrategy,
    ProjectType,
    RequirementDecision,
    StageStatus,
)


def test_cli_has_s12_command_groups(tmp_path, monkeypatch) -> None:
    home = tmp_path / "aes-home"
    home.mkdir()
    monkeypatch.setenv("AES_HOME", str(home))
    runner = CliRunner()
    from aes_cli.cli import app

    result = runner.invoke(app, ["--help"])
    assert result.exit_code == 0
    for group in ("project", "migrate", "worktree", "experience"):
        assert group in result.output


def test_project_create_and_blueprint_cli(tmp_path, monkeypatch) -> None:
    home = tmp_path / "aes-home"
    home.mkdir()
    monkeypatch.setenv("AES_HOME", str(home))
    runner = CliRunner()
    from aes_cli.cli import app

    created = runner.invoke(
        app,
        [
            "project", "create",
            "--project-id", "cli-agent",
            "--project-type", "NEW_PROJECT",
            "--title", "CLI Agent",
            "--goal", "Build a CLI agent",
            "--json",
        ],
    )
    assert created.exit_code == 0, created.output
    intent = json.loads(created.output)
    assert intent["intent_id"].startswith("INT-")
    blueprint = runner.invoke(
        app,
        [
            "project", "blueprint", "cli-agent",
            "--profiles", "base-agent",
            "--release", "1.0.0",
            "--json",
        ],
    )
    assert blueprint.exit_code == 0, blueprint.output
    data = json.loads(blueprint.output)
    assert data["validation"]["valid"] is True


def test_migrate_and_worktree_cli_groups(tmp_path, monkeypatch) -> None:
    home = tmp_path / "aes-home"
    home.mkdir()
    monkeypatch.setenv("AES_HOME", str(home))
    runner = CliRunner()
    from aes_cli.cli import app

    worktrees = runner.invoke(app, ["worktree", "list", "--json"])
    assert worktrees.exit_code == 0, worktrees.output
    assert json.loads(worktrees.output)["worktrees"] == []
    candidates = runner.invoke(app, ["experience", "candidates", "--json"])
    assert candidates.exit_code == 0
    assert json.loads(candidates.output)["candidates"] == []


def test_s12_enum_contract() -> None:
    assert {item.value for item in ProjectType} == {
        "NEW_PROJECT", "EXISTING_PROJECT", "PARTIAL_PROJECT",
        "LEGACY_PROJECT", "NON_AGENT_PROJECT", "UNKNOWN_PROJECT",
    }
    assert [item.value for item in StageStatus][:6] == [
        "PLANNED", "READY_FOR_APPROVAL", "APPROVED", "PREPARING", "EXECUTING", "VERIFYING",
    ]
    assert GapStatus.REVIEW_REQUIRED.value == "REVIEW_REQUIRED"
    assert RequirementDecision.ASSUMED.value == "ASSUMED"
    assert MigrationStrategy.SECURITY_FIRST.value == "SECURITY_FIRST"
