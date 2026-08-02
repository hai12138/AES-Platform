"""S3 acceptance: deterministic compile, incremental, traceability, status."""

from __future__ import annotations

from pathlib import Path

import pytest

from aes_book.compiler import BookCompiler, CompileStatus
from aes_book.compiler.model import MatchKind
from aes_book.fixtures import build_ai_agent_book_like_fixture
from aes_book.mirror import MirrorManager
from aes_book.policy import default_ai_agent_book_definition
from aes_book.storage.compiler_repository import CompilerRepository
from aes_book.storage.repository import SourceRepository
from aes_storage.engine import build_sqlite_url, open_storage
from aes_storage.migrate import upgrade_to_head


@pytest.fixture
def acceptance(tmp_path: Path):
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
        "snapshot": snapshot,
        "definition": definition,
    }
    handle.close()


def test_s3_end_to_end_acceptance(acceptance: dict) -> None:
    compiler = acceptance["compiler"]
    mirror = acceptance["mirror"]
    fixture = acceptance["fixture"]

    # 1) Deterministic full compile.
    first = compiler.compile(acceptance["snapshot"])
    assert first.run.status is CompileStatus.COMPILED
    assert first.run.usable is True
    rebuilt = compiler.compile(acceptance["snapshot"], full_rebuild=True)
    assert rebuilt.run.output_hash == first.run.output_hash
    reference_run = rebuilt.run

    # 2) Every block is traceable to file and line.
    for block in first.blocks:
        assert block.file_path
        assert block.start_line >= 1
        assert block.end_line >= block.start_line
        assert block.content_hash

    # 3) Title move produces an explainable diff.
    fixture.write("book/chapter1.md", "## 移动后的标题\n\n# 第 1 章\n\n正文\n")
    fixture.commit("move heading")
    snapshot2 = mirror.sync(acceptance["definition"]).snapshot
    second = compiler.compile(snapshot2)
    diff = compiler.diff(reference_run.run_id, second.run.run_id)
    assert diff["added"] or diff["modified"] or diff["removed"]

    # 4) Code blocks are intact (fixture contains fenced code in a new file).
    fixture.write("book/code.md", "# 代码\n\n```python\nprint('完整')\n```\n")
    fixture.commit("add code file")
    snapshot3 = mirror.sync(acceptance["definition"]).snapshot
    third = compiler.compile(snapshot3)
    code_blocks = [b for b in third.blocks if b.block_type.value == "CODE_BLOCK"]
    assert code_blocks
    assert "print('完整')" in code_blocks[-1].raw_content

    # 5) Incremental mappings exist for the unchanged files.
    assert third.run.incremental is True
    kinds = {m["match_kind"] for m in third.mappings}
    assert MatchKind.UNCHANGED.value in kinds

    # 6) State machine and persistence are consistent.
    runs = compiler.compiler_repository.list_runs(snapshot3.snapshot_id)
    assert runs
    assert compiler.status(snapshot3.snapshot_id) is CompileStatus.COMPILED
