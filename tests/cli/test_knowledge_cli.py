"""aes knowledge / aes evidence CLI commands."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from typer.testing import CliRunner

from aes_knowledge.model import ReviewStatus
from tests.fixtures.knowledge_helpers import build_knowledge_harness


def test_knowledge_build_status_list_inspect(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    home = tmp_path / "aes-home"
    home.mkdir()
    harness = build_knowledge_harness(tmp_path, home=home)
    compile_run = harness["compiler"].compile(harness["snapshot"])
    harness["atomizer"].atomize(compile_run.run.run_id)
    harness["handle"].close()
    monkeypatch.setenv("AES_HOME", str(home))

    from aes_cli.cli import app

    runner = CliRunner()
    status = runner.invoke(app, ["knowledge", "status", compile_run.run.run_id, "--json"])
    assert status.exit_code == 0
    assert json.loads(status.output)["status"] == "COMPLETED"

    listing = runner.invoke(app, ["knowledge", "list", "--json"])
    assert listing.exit_code == 0
    atoms = json.loads(listing.output)
    assert atoms
    atom_id = atoms[0]["knowledge_id"]

    inspected = runner.invoke(app, ["knowledge", "inspect", atom_id, "--json"])
    assert inspected.exit_code == 0
    assert json.loads(inspected.output)["knowledge_id"] == atom_id


def test_knowledge_accept_dry_run_and_applied(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    home = tmp_path / "aes-home"
    home.mkdir()
    harness = build_knowledge_harness(tmp_path, home=home)
    compile_run = harness["compiler"].compile(harness["snapshot"])
    harness["atomizer"].atomize(compile_run.run.run_id)
    atoms = harness["knowledge_repository"].list_atoms(status="REVIEW_REQUIRED")
    target = atoms[0].knowledge_id
    harness["handle"].close()
    monkeypatch.setenv("AES_HOME", str(home))

    from aes_cli.cli import app

    runner = CliRunner()
    dry = runner.invoke(
        app, ["knowledge", "accept", target, "--reason", "dry", "--dry-run", "--json"]
    )
    assert dry.exit_code == 0
    assert json.loads(dry.output)["applied"] is False

    applied = runner.invoke(
        app, ["knowledge", "accept", target, "--reason", "confirmed", "--json"]
    )
    assert applied.exit_code == 0
    assert json.loads(applied.output)["applied"] is True

    missing_reason = runner.invoke(app, ["knowledge", "accept", target])
    assert missing_reason.exit_code != 0


def test_knowledge_trace_and_evidence_commands(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    home = tmp_path / "aes-home"
    home.mkdir()
    harness = build_knowledge_harness(tmp_path, home=home)
    compile_run = harness["compiler"].compile(harness["snapshot"])
    harness["atomizer"].atomize(compile_run.run.run_id)
    atoms = harness["knowledge_repository"].list_atoms()
    atom_id = atoms[0].knowledge_id
    harness["handle"].close()
    monkeypatch.setenv("AES_HOME", str(home))

    from aes_cli.cli import app

    runner = CliRunner()
    traced = runner.invoke(app, ["knowledge", "trace", atom_id, "--json"])
    assert traced.exit_code == 0
    data = json.loads(traced.output)
    assert data["found"] is True

    validated = runner.invoke(app, ["evidence", "validate", "--json"])
    assert validated.exit_code == 0
    assert json.loads(validated.output)["valid"] is True
