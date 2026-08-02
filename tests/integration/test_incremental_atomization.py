"""S4 incremental atomization: reuse, modify, delete, orphan handling."""

from __future__ import annotations

from pathlib import Path

import pytest

from aes_knowledge.model import ReviewStatus
from tests.fixtures.knowledge_helpers import build_knowledge_harness


@pytest.fixture
def harness(tmp_path: Path):
    return build_knowledge_harness(tmp_path)


def _compile_and_atomize(harness: dict):
    snapshot = harness["mirror"].sync(harness["definition"]).snapshot
    compile_run = harness["compiler"].compile(snapshot)
    return harness["atomizer"].atomize(compile_run.run.run_id), compile_run, snapshot


def test_unchanged_blocks_reuse_atoms(harness: dict) -> None:
    first, _run, _snap = _compile_and_atomize(harness)
    fixture = harness["fixture"]
    fixture.write("book/chapter9.md", "# 第 9 章\n\n新增章节。\n")
    fixture.commit("add chapter9")
    second, _run2, _snap2 = _compile_and_atomize(harness)
    assert second.run.incremental is True
    assert second.run.reused_atom_ids
    assert len(second.run.reused_atom_ids) >= 1


def test_modified_block_creates_new_atoms(harness: dict) -> None:
    _first, _run, _snap = _compile_and_atomize(harness)
    fixture = harness["fixture"]
    fixture.write(
        "book/chapter1.md",
        "# 第 1 章 修改\n\n**上下文窗口**是指 Agent 单次决策可用的信息总量。\n",
    )
    fixture.commit("modify chapter1")
    second, _run2, _snap2 = _compile_and_atomize(harness)
    assert second.run.counts["created"] >= 1


def test_deleted_block_orphans_atoms(harness: dict) -> None:
    _first, _run, _snap = _compile_and_atomize(harness)
    fixture = harness["fixture"]
    fixture.remove("book/chapter1.md")
    fixture.commit("delete chapter1")
    _second, _run2, _snap2 = _compile_and_atomize(harness)
    atoms = harness["knowledge_repository"].list_atoms()
    orphaned = [
        atom
        for atom in atoms
        if atom.review_status is ReviewStatus.REVIEW_REQUIRED
        and "removed" in (atom.review_reason or "")
    ]
    assert orphaned, "atoms losing all sources must leave ACCEPTED"


def test_renamed_file_keeps_logical_continuity(harness: dict) -> None:
    first, _run, _snap = _compile_and_atomize(harness)
    fixture = harness["fixture"]
    fixture.move("book/chapter2.md", "book/chapter2-renamed.md")
    fixture.commit("rename chapter2")
    second, _run2, _snap2 = _compile_and_atomize(harness)
    first_hashes = {atom.content_hash for atom in first.atoms}
    second_hashes = {atom.content_hash for atom in second.atoms}
    assert first_hashes & second_hashes, "unchanged content must keep atom identity across rename"
    renamed_sources = {
        source["source_block_id"]
        for atom in second.atoms
        for source in harness["knowledge_repository"].atom_sources(atom.knowledge_id)
        if "chapter2-renamed" in source["source_block_id"]
    }
    assert renamed_sources
