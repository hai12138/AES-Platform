"""Integration tests: incremental discovery and upstream-change handling."""

from __future__ import annotations

from aes_book.policy import default_ai_agent_book_definition
from tests.fixtures.experiment_helpers import build_experiment_harness


def test_new_snapshot_creates_new_candidates(tmp_path) -> None:  # noqa: ANN001
    harness = build_experiment_harness(tmp_path)
    first = harness["service"].discover(harness["compile_run"])
    assert first["created"] >= 3

    # add a new experiment declaration to the fixture
    harness["fixture"].write(
        "book/chapter6.md",
        "# 第 6 章\n\n### 实验 6-1\n\n实验目的：新实验。\n\n验收门禁：通过。\n",
    )
    harness["fixture"].commit("add chapter 6")
    definition = default_ai_agent_book_definition(
        pinned_branch="main",
        repository_url=str(harness["fixture"].root),
    )
    new_snapshot = harness["mirror"].sync(definition).snapshot
    compile_result = harness["compiler"].compile(
        new_snapshot, incremental=True, full_rebuild=False
    )
    second = harness["service"].discover(compile_result.run.run_id)
    assert second["created"] >= 1
    assert any("6-1" in item["experiment_id"] for item in second["candidates"])
    # old candidates preserved
    all_candidates = harness["service"].candidates()
    assert any("4-1" in item["experiment_id"] for item in all_candidates)


def test_modified_declaration_is_new_candidate(tmp_path) -> None:  # noqa: ANN001
    harness = build_experiment_harness(tmp_path)
    harness["service"].discover(harness["compile_run"])
    # change the purpose of 4-1
    harness["fixture"].write(
        "book/chapter4.md",
        "# 第 4 章\n\n## 4.1 记忆实验\n\n### 实验 4-1\n\n"
        "实验目的：修改后的目的。\n\n验收门禁：恢复率不低于 0.9。\n",
    )
    harness["fixture"].commit("modify experiment 4-1")
    definition = default_ai_agent_book_definition(
        pinned_branch="main",
        repository_url=str(harness["fixture"].root),
    )
    new_snapshot = harness["mirror"].sync(definition).snapshot
    compile_result = harness["compiler"].compile(
        new_snapshot, incremental=True, full_rebuild=False
    )
    result = harness["service"].discover(compile_result.run.run_id)
    assert result["created"] >= 1


def test_experiments_are_not_deleted_on_upstream_change(tmp_path) -> None:  # noqa: ANN001
    harness = build_experiment_harness(tmp_path)
    harness["service"].discover(harness["compile_run"])
    candidates = harness["service"].candidates()
    candidate = next(item for item in candidates if item["experiment_number"] == "4-1")
    registered = harness["service"].register(candidate["candidate_id"], reason="ok")
    # upstream removes the declaration file entirely
    harness["fixture"].write("book/chapter4.md", "# 第 4 章\n\n已删除实验。\n")
    harness["fixture"].commit("remove experiment 4-1")
    definition = default_ai_agent_book_definition(
        pinned_branch="main",
        repository_url=str(harness["fixture"].root),
    )
    new_snapshot = harness["mirror"].sync(definition).snapshot
    compile_result = harness["compiler"].compile(
        new_snapshot, incremental=True, full_rebuild=False
    )
    harness["service"].discover(compile_result.run.run_id)
    still_there = harness["service"].status(registered["experiment_id"])
    assert still_there["registry_status"] == "REGISTERED"
