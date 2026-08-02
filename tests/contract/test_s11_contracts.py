"""S11 public contract tests: CLI surface and status vocabulary."""

from __future__ import annotations

import json

from typer.testing import CliRunner

from aes_mcp.errors import ResultStatus
from aes_mcp.model import PermissionClass


def test_cli_has_s11_command_groups(tmp_path, monkeypatch) -> None:
    home = tmp_path / "aes-home"
    home.mkdir()
    monkeypatch.setenv("AES_HOME", str(home))
    runner = CliRunner()
    from aes_cli.cli import app

    result = runner.invoke(app, ["--help"])
    assert result.exit_code == 0
    for group in ("mcp", "tools", "adapters"):
        assert f"[{group}]" in result.output or group in result.output


def test_mcp_status_exposes_protocols(tmp_path, monkeypatch) -> None:
    home = tmp_path / "aes-home"
    home.mkdir()
    monkeypatch.setenv("AES_HOME", str(home))
    runner = CliRunner()
    from aes_cli.cli import app

    result = runner.invoke(app, ["mcp", "status", "--json"])
    assert result.exit_code == 0, result.output
    data = json.loads(result.output)
    assert data["supported_protocol_versions"] == ["2026-07-28", "2025-11-25"]
    assert data["tasks_status"] == "UNSUPPORTED_BY_SDK"
    assert data["tools"] >= 40


def test_adapters_list_and_compatibility(tmp_path, monkeypatch) -> None:
    home = tmp_path / "aes-home"
    home.mkdir()
    monkeypatch.setenv("AES_HOME", str(home))
    runner = CliRunner()
    from aes_cli.cli import app

    result = runner.invoke(app, ["adapters", "list", "--json"])
    assert result.exit_code == 0, result.output
    adapters = json.loads(result.output)["adapters"]
    assert {item["adapter_id"] for item in adapters} == {
        "claude-code", "codex", "github-copilot", "cursor", "gemini-cli",
        "generic-agent-skills", "agents-md", "mcp-only", "cli-only",
    }
    compat = runner.invoke(app, ["adapters", "compatibility", "--json"])
    assert compat.exit_code == 0
    assert len(json.loads(compat.output)["capability_matrix"]) == 9


def test_tools_integrate_requires_approval(tmp_path, monkeypatch) -> None:
    home = tmp_path / "aes-home"
    home.mkdir()
    monkeypatch.setenv("AES_HOME", str(home))
    runner = CliRunner()
    from aes_cli.cli import app

    target = tmp_path / "project"
    target.mkdir()
    result = runner.invoke(
        app,
        ["tools", "integrate", "claude-code", "--target", str(target), "--dry-run", "--json"],
    )
    assert result.exit_code == 0, result.output
    data = json.loads(result.output)
    plan = data["plan"]
    assert data["approval_required"] is True
    assert plan["plan_id"].startswith("IPL-")
    # Real install without approval fails.
    blocked = runner.invoke(
        app,
        ["tools", "integrate", "claude-code", "--target", str(target)],
    )
    assert blocked.exit_code == 3


def test_permission_and_status_vocabulary_contract() -> None:
    assert {c.value for c in PermissionClass} == {
        "READ_ONLY", "ANALYSIS", "PLAN", "STATE_CHANGE", "EXECUTION", "ADMIN",
    }
    assert [s.value for s in ResultStatus] == [
        "SUCCESS", "PARTIAL", "REVIEW_REQUIRED", "APPROVAL_REQUIRED", "BLOCKED",
        "NOT_SUPPORTED", "NOT_FOUND", "INVALID_INPUT", "TIMEOUT", "CANCELLED", "ERROR",
    ]
