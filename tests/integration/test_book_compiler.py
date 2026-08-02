"""S3 integration: deterministic compile, incremental, mappings, failure states."""

from __future__ import annotations

from pathlib import Path

import pytest

from aes_book.compiler import BookCompiler, CompileStatus
from aes_book.compiler.model import MatchKind
from aes_book.errors import SyncError
from aes_book.fixtures import GitFixtureBuilder, build_ai_agent_book_like_fixture
from aes_book.mirror import MirrorManager
from aes_book.policy import default_ai_agent_book_definition
from aes_book.storage.compiler_repository import CompilerRepository
from aes_book.storage.repository import SourceRepository
from aes_core.errors import SnapshotError
from aes_storage.engine import build_sqlite_url, open_storage
from aes_storage.migrate import upgrade_to_head


@pytest.fixture
def harness(tmp_path: Path):
    fixture = build_ai_agent_book_like_fixture(tmp_path / "fixture")
    url = build_sqlite_url(tmp_path / "aes.sqlite3")
    upgrade_to_head(url)
    handle = open_storage(url)
    repository = SourceRepository(handle)
    mirror = MirrorManager(tmp_path / "sources", repository)
    compiler = BookCompiler(
        tmp_path / "sources",
        repository,
        CompilerRepository(handle),
        verifier=mirror.verify_snapshot,
    )
    definition = default_ai_agent_book_definition(
        pinned_branch="main",
        repository_url=str(fixture.root),
    )
    snapshot = mirror.sync(definition).snapshot
    yield {
        "fixture": fixture,
        "mirror": mirror,
        "compiler": compiler,
        "repository": repository,
        "handle": handle,
        "snapshot": snapshot,
    }
    handle.close()


def _recompile(harness: dict):
    definition = default_ai_agent_book_definition(
        pinned_branch="main",
        repository_url=str(harness["fixture"].root),
    )
    snapshot = harness["mirror"].sync(definition).snapshot
    return harness["compiler"].compile(snapshot), snapshot


def test_full_compile_is_deterministic_and_idempotent(harness: dict) -> None:
    compiler = harness["compiler"]
    first = compiler.compile(harness["snapshot"])
    assert first.run.status is CompileStatus.COMPILED
    assert first.run.usable is True
    assert first.run.block_count == len(first.blocks)
    assert first.run.output_hash

    again = compiler.compile(harness["snapshot"])
    assert again.run.run_id == first.run.run_id  # idempotent

    rebuilt = compiler.compile(harness["snapshot"], full_rebuild=True)
    assert rebuilt.run.output_hash == first.run.output_hash
    assert rebuilt.run.block_count == first.run.block_count
    assert [b.snapshot_block_id for b in rebuilt.blocks] == [
        b.snapshot_block_id for b in first.blocks
    ]


def test_incremental_reuses_unchanged_files(harness: dict) -> None:
    compiler = harness["compiler"]
    first = compiler.compile(harness["snapshot"])
    fixture = harness["fixture"]
    fixture.write("book/chapter3.md", "# 第 3 章\n\n新章节内容\n")
    fixture.commit("add chapter 3")
    second, _snapshot = _recompile(harness)

    assert second.run.incremental is True
    assert second.run.based_on_run_id == first.run.run_id
    # chapter1.md blocks are reused (identical logical ids, new snapshot ids).
    old_ch1 = {b.logical_block_id for b in first.blocks if b.file_path == "book/chapter1.md"}
    new_ch1 = {b.logical_block_id for b in second.blocks if b.file_path == "book/chapter1.md"}
    assert old_ch1 == new_ch1
    assert old_ch1
    # New chapter blocks are present.
    new_ch3 = [b for b in second.blocks if b.file_path == "book/chapter3.md"]
    assert new_ch3


def test_incremental_mappings_kinds(harness: dict) -> None:
    compiler = harness["compiler"]
    first = compiler.compile(harness["snapshot"])
    fixture = harness["fixture"]
    fixture.write("book/chapter1.md", "# 第 1 章 修改\n\n修改后的正文\n")
    fixture.commit("modify chapter1")
    second, _snapshot = _recompile(harness)

    mappings = {m["match_kind"] for m in second.mappings}
    assert MatchKind.UNCHANGED.value in mappings
    assert MatchKind.MODIFIED.value in mappings


def test_rename_produces_renamed_mapping(harness: dict) -> None:
    compiler = harness["compiler"]
    first = compiler.compile(harness["snapshot"])
    fixture = harness["fixture"]
    fixture.move("book/chapter2.md", "book/chapter2-renamed.md")
    fixture.commit("rename chapter2")
    second, _snapshot = _recompile(harness)

    renamed = [m for m in second.mappings if m["match_kind"] == MatchKind.RENAMED.value]
    assert renamed, "rename must produce RENAMED identity mappings"
    assert all(m["previous_block_id"] for m in renamed)


def test_delete_marks_removed(harness: dict) -> None:
    compiler = harness["compiler"]
    first = compiler.compile(harness["snapshot"])
    fixture = harness["fixture"]
    fixture.remove("book/chapter2.md")
    fixture.commit("delete chapter2")
    second, _snapshot = _recompile(harness)

    removed = [m for m in second.mappings if m["match_kind"] == MatchKind.REMOVED.value]
    assert removed
    assert all(m["block_id"] is None for m in removed)
    assert all(m["previous_block_id"] for m in removed)
    assert not any(b.file_path == "book/chapter2.md" for b in second.blocks)


def test_partial_when_one_file_fails(harness: dict) -> None:
    fixture = harness["fixture"]
    fixture.write_bytes("book/broken.md", b"\xff\xfe\x00\x01 not utf-8")
    fixture.commit("add broken file")
    result, _snapshot = _recompile(harness)
    assert result.run.status is CompileStatus.PARTIAL
    assert result.run.usable is False
    assert result.run.failed_file_count == 1
    assert any(d.code == "file-compile-failed" for d in result.diagnostics)
    # Other documents still compiled and are usable for inspection.
    assert result.run.succeeded_file_count >= 1


def test_compile_refused_for_unverified_snapshot(harness: dict) -> None:
    compiler = BookCompiler(
        harness["mirror"].sources_root,
        harness["repository"],
        CompilerRepository(harness["handle"]),
        verifier=lambda _snapshot_id: False,
    )
    with pytest.raises(SnapshotError):
        compiler.compile(harness["snapshot"])


def test_failed_compile_persists_failed_run(harness: dict, monkeypatch: pytest.MonkeyPatch) -> None:
    compiler = harness["compiler"]

    def _boom(*args: object, **kwargs: object) -> None:
        raise RuntimeError("simulated persist failure")

    monkeypatch.setattr(
        harness["compiler"].compiler_repository,
        "persist_compile",
        _boom,
    )
    with pytest.raises(RuntimeError):
        compiler.compile(harness["snapshot"], full_rebuild=True)
    runs = harness["compiler"].compiler_repository.list_runs(harness["snapshot"].snapshot_id)
    assert runs and runs[-1].status is CompileStatus.FAILED
    assert runs[-1].errors
    assert runs[-1].usable is False


def test_oversized_file_produces_partial(harness: dict) -> None:
    fixture = harness["fixture"]
    fixture.write("book/huge.md", "# 大文件\n\n" + ("x" * (12 * 1024 * 1024)))
    fixture.commit("add huge file")
    result, _snapshot = _recompile(harness)
    assert result.run.status is CompileStatus.PARTIAL
    assert any("max_file_bytes" in d.message for d in result.diagnostics)


def test_compile_diff_between_snapshots(harness: dict) -> None:
    compiler = harness["compiler"]
    first = compiler.compile(harness["snapshot"])
    fixture = harness["fixture"]
    fixture.write("book/chapter3.md", "# 3\n")
    fixture.commit("add chapter3")
    second, snapshot2 = _recompile(harness)
    diff = compiler.diff(first.run.run_id, second.run.run_id)
    assert diff["added"]
    assert diff["old_snapshot"] == harness["snapshot"].snapshot_id
    assert diff["new_snapshot"] == snapshot2.snapshot_id
