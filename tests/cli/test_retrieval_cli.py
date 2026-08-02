"""aes knowledge index/search/context/cite + aes retrieval CLI commands."""

from __future__ import annotations

import json
from pathlib import Path

from typer.testing import CliRunner

from tests.fixtures.retrieval_helpers import build_retrieval_harness


def _home_harness(tmp_path: Path):
    home = tmp_path / "aes-home"
    home.mkdir()
    harness = build_retrieval_harness(tmp_path, home=home)
    harness["handle"].close()
    return home


def test_knowledge_index_and_status(tmp_path: Path, monkeypatch) -> None:
    home = _home_harness(tmp_path)
    monkeypatch.setenv("AES_HOME", str(home))
    runner = CliRunner()
    from aes_cli.cli import app

    result = runner.invoke(app, ["knowledge", "index", "--json"])
    assert result.exit_code == 0, result.output
    data = json.loads(result.output)
    assert data["status"] == "READY"
    assert data["document_count"] > 0

    status = runner.invoke(app, ["knowledge", "index-status", "--json"])
    assert status.exit_code == 0
    assert json.loads(status.output)["active_snapshot_id"] == data["snapshot_id"]

    validated = runner.invoke(app, ["knowledge", "index-validate"])
    assert validated.exit_code == 0
    assert "issues" in validated.output


def test_knowledge_search_terminal_and_json(
    tmp_path: Path, monkeypatch
) -> None:
    home = _home_harness(tmp_path)
    monkeypatch.setenv("AES_HOME", str(home))
    runner = CliRunner()
    from aes_cli.cli import app

    runner.invoke(app, ["knowledge", "index"])
    result = runner.invoke(
        app,
        ["knowledge", "search", "AES-500-001", "--format", "json", "--top-k", "3"],
    )
    assert result.exit_code == 0, result.output
    data = json.loads(result.output)
    assert data["results"][0]["entity_id"] == "AES-500-001"
    assert data["results"][0]["group"] == "exact"

    terminal = runner.invoke(
        app, ["knowledge", "search", "外部工具调用必须设置超时", "--top-k", "3"]
    )
    assert terminal.exit_code == 0
    assert "AES-500-001" in terminal.output


def test_knowledge_search_filters(tmp_path: Path, monkeypatch) -> None:
    home = _home_harness(tmp_path)
    monkeypatch.setenv("AES_HOME", str(home))
    runner = CliRunner()
    from aes_cli.cli import app

    runner.invoke(app, ["knowledge", "index"])
    default = runner.invoke(
        app, ["knowledge", "search", "循环 终止", "--format", "json", "--top-k", "10"]
    )
    default_results = json.loads(default.output)["results"]
    assert not any(r["entity_id"] == "CAND-9001" for r in default_results)
    research = runner.invoke(
        app,
        [
            "knowledge", "search", "循环 终止",
            "--include-candidates", "--format", "json", "--top-k", "10",
        ],
    )
    research_results = json.loads(research.output)["results"]
    assert any(r["entity_id"] == "CAND-9001" for r in research_results)


def test_knowledge_context_and_cite(tmp_path: Path, monkeypatch) -> None:
    home = _home_harness(tmp_path)
    monkeypatch.setenv("AES_HOME", str(home))
    runner = CliRunner()
    from aes_cli.cli import app

    runner.invoke(app, ["knowledge", "index"])
    search = runner.invoke(
        app, ["knowledge", "search", "AES-500-001", "--format", "json"]
    )
    run_id = json.loads(search.output)["run_id"]

    context = runner.invoke(
        app,
        ["knowledge", "context", "外部工具调用必须设置超时", "--budget-tokens", "1500", "--json"],
    )
    assert context.exit_code == 0, context.output
    package = json.loads(context.output)
    assert package["used_tokens"] <= 1500
    assert package["sections"]

    cite = runner.invoke(app, ["knowledge", "cite", run_id, "--json"])
    assert cite.exit_code == 0, cite.output
    citations = json.loads(cite.output)["citations"]
    assert citations
    assert any(citation["valid"] for citation in citations)


def test_retrieval_dataset_and_evaluate(tmp_path: Path, monkeypatch) -> None:
    home = _home_harness(tmp_path)
    monkeypatch.setenv("AES_HOME", str(home))
    runner = CliRunner()
    from aes_cli.cli import app

    runner.invoke(app, ["knowledge", "index"])
    dataset = runner.invoke(
        app,
        [
            "retrieval", "evaluate",
            "--dataset", "tests/fixtures/retrieval_dataset.yaml",
            "--configs", "exact-only,bm25-only,hybrid",
            "--top-k", "10", "--json",
        ],
    )
    assert dataset.exit_code == 0, dataset.output
    data = json.loads(dataset.output)
    assert data["eval_run_id"].startswith("EVAL-")
    assert set(data["configs"]) == {"exact-only", "bm25-only", "hybrid"}

    listing = runner.invoke(app, ["retrieval", "dataset", "list", "--json"])
    assert listing.exit_code == 0
    assert json.loads(listing.output)["datasets"][0]["dataset_id"] == "DS-7001"

    inspected = runner.invoke(
        app, ["retrieval", "dataset", "inspect", "DS-7001", "--json"]
    )
    assert inspected.exit_code == 0
    assert json.loads(inspected.output)["cases"]

    report = runner.invoke(
        app, ["retrieval", "report", data["eval_run_id"], "--markdown"]
    )
    assert report.exit_code == 0
    assert "| config |" in report.output

    comparison = runner.invoke(
        app, ["retrieval", "compare", data["eval_run_id"], "--json"]
    )
    assert comparison.exit_code == 0
    assert "hybrid" in json.loads(comparison.output)["comparison"]
