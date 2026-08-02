"""aes book CLI commands (frozen names + S3 extensions)."""

from __future__ import annotations

import os
from pathlib import Path

import pytest
from typer.testing import CliRunner

from aes_book.fixtures import build_ai_agent_book_like_fixture
from aes_book.mirror import MirrorManager
from aes_book.policy import default_ai_agent_book_definition
from aes_book.storage.repository import SourceRepository
from aes_storage.engine import build_sqlite_url, open_storage
from aes_storage.migrate import upgrade_to_head


@pytest.fixture
def env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    home = tmp_path / "aes-home"
    home.mkdir()
    fixture = build_ai_agent_book_like_fixture(tmp_path / "fixture")
    db_url = build_sqlite_url(home / "db" / "aes.sqlite3")
    upgrade_to_head(db_url)
    handle = open_storage(db_url)
    mirror = MirrorManager(home / "sources", SourceRepository(handle))
    snapshot = mirror.sync(
        default_ai_agent_book_definition(
            pinned_branch="main",
            repository_url=str(fixture.root),
        )
    ).snapshot
    handle.close()
    monkeypatch.setenv("AES_HOME", str(home))
    yield {"home": home, "snapshot": snapshot}


def test_cli_compile_and_status_and_inspect(env: dict) -> None:
    runner = CliRunner()
    from aes_cli.cli import app

    snapshot_id = env["snapshot"].snapshot_id
    result = runner.invoke(app, ["book", "compile", snapshot_id, "--json"])
    assert result.exit_code == 0, result.output
    import json

    data = json.loads(result.output)
    assert data["status"] == "COMPILED"
    assert data["usable"] is True
    assert data["block_count"] > 0

    status_result = runner.invoke(app, ["book", "status", snapshot_id, "--json"])
    assert status_result.exit_code == 0
    assert '"COMPILED"' in status_result.output

    inspect_result = runner.invoke(app, ["book", "inspect", snapshot_id, "--json"])
    assert inspect_result.exit_code == 0
    assert "BOOK_CHAPTER" in inspect_result.output


def test_cli_inspect_block_and_validate_and_diff(env: dict) -> None:
    from aes_cli.cli import app
    from aes_book.compiler import BookCompiler
    from aes_book.storage.compiler_repository import CompilerRepository
    from aes_storage.engine import open_storage

    runner = CliRunner()
    snapshot_id = env["snapshot"].snapshot_id
    runner.invoke(app, ["book", "compile", snapshot_id])

    db_url = build_sqlite_url(env["home"] / "db" / "aes.sqlite3")
    handle = open_storage(db_url)
    compiler = BookCompiler(
        env["home"] / "sources",
        SourceRepository(handle),
        CompilerRepository(handle),
    )
    result = compiler.inspect(snapshot_id)
    assert result is not None
    block_id = result.blocks[1].snapshot_block_id
    handle.close()

    block_result = runner.invoke(app, ["book", "inspect-block", block_id, "--json"])
    assert block_result.exit_code == 0
    assert block_id in block_result.output

    validate_result = runner.invoke(app, ["book", "validate", snapshot_id, "--json"])
    assert validate_result.exit_code == 0
    assert "diagnostics" in validate_result.output

    diff_result = runner.invoke(app, ["book", "diff", snapshot_id, snapshot_id, "--json"])
    assert diff_result.exit_code == 0
    assert "unchanged" in diff_result.output


def test_cli_unknown_snapshot_exits_nonzero(env: dict) -> None:
    from aes_cli.cli import app

    runner = CliRunner()
    result = runner.invoke(app, ["book", "compile", "unknown-snapshot"])
    assert result.exit_code != 0
