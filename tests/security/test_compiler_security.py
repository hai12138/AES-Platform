"""S3 security: malicious input, path safety, resource limits, rollback."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from aes_book.compiler import BookCompiler, CompileStatus
from aes_book.compiler.errors import CompileLimitError
from aes_book.compiler.normalize import normalize_text
from aes_book.compiler.parser import MarkdownParser
from aes_book.fixtures import build_ai_agent_book_like_fixture
from aes_book.mirror import MirrorManager
from aes_book.policy import default_ai_agent_book_definition
from aes_book.storage.compiler_repository import CompilerRepository
from aes_book.storage.repository import SourceRepository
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
    snapshot = mirror.sync(
        default_ai_agent_book_definition(
            pinned_branch="main",
            repository_url=str(fixture.root),
        )
    ).snapshot
    yield {"fixture": fixture, "mirror": mirror, "compiler": compiler, "handle": handle, "snapshot": snapshot}
    handle.close()


def _recompile(harness: dict):
    snapshot = harness["mirror"].sync(
        default_ai_agent_book_definition(
            pinned_branch="main",
            repository_url=str(harness["fixture"].root),
        )
    ).snapshot
    return harness["compiler"].compile(snapshot), snapshot


def test_binary_masquerading_as_markdown_fails(harness: dict) -> None:
    harness["fixture"].write_bytes("book/fake.md", b"\x00\x01\x02 binary")
    harness["fixture"].commit("add binary")
    result, _snapshot = _recompile(harness)
    assert result.run.status is CompileStatus.PARTIAL
    assert any("NUL bytes" in d.message for d in result.diagnostics)


def test_deep_nesting_limited(tmp_path: Path) -> None:
    from aes_book.compiler.blocks import BlockBuilder
    from aes_book.compiler.parser import MarkdownTree, Node
    from aes_book.model import SnapshotMetadata, SnapshotStatus
    from datetime import datetime
    from markdown_it.token import Token

    commit = "a" * 40
    snapshot = SnapshotMetadata(
        snapshot_id=f"x:{commit}",
        source_id="x",
        repository_url="u",
        branch="main",
        commit_sha=commit,
        sync_time=datetime.now(),
        canonical_language="zh-CN",
        canonical_path="book/",
        license_id=None,
        license_review_required=False,
        file_count=0,
        chapter_count=0,
        experiment_count=0,
        external_repository_count=0,
        content_hash="0" * 64,
        manifest_hash="0" * 64,
        status=SnapshotStatus.READY,
        status_file_path=None,
        status_file_hash=None,
        parser_version="0.1.0",
        meta={},
        created_at=datetime.now(),
    )
    root = Node(token=Token("document", "", 0))
    current = root
    for _depth in range(80):
        child = Node(token=Token("blockquote_open", "blockquote", 1, map=[1, 2]))
        current.append(child)
        current = child
    tree = MarkdownTree(root=root, tokens=[], lines=["x"])
    builder = BlockBuilder(
        snapshot,
        "book/deep.md",
        "x",
        ["x"],
        max_depth=64,
    )
    with pytest.raises(CompileLimitError):
        builder.build(tree, "doc:deep")


def test_overlong_line_limited(harness: dict) -> None:
    harness["fixture"].write("book/long.md", "# t\n\n" + "a" * 200000 + "\n")
    harness["fixture"].commit("add long line")
    result, _snapshot = _recompile(harness)
    assert result.run.status is CompileStatus.PARTIAL
    assert any("over-long line" in d.message for d in result.diagnostics)


def test_symlink_snapshot_file_refused(harness: dict) -> None:
    target = Path(harness["fixture"].root) / "book" / "chapter1.md"
    link = Path(harness["fixture"].root) / "book" / "evil-link.md"
    try:
        os.symlink(target, link)
    except OSError as exc:
        if os.name == "nt":
            pytest.skip(f"Windows lacks symlink permission: {exc}")
        raise
    harness["fixture"]._run(["add", "book/evil-link.md"])
    harness["fixture"].commit("add symlink")
    result, _snapshot = _recompile(harness)
    assert result.run.status is CompileStatus.PARTIAL
    assert any("symlink" in d.message.lower() for d in result.diagnostics)


def test_failed_compile_leaves_no_half_rows(harness: dict) -> None:
    compiler = harness["compiler"]
    original_persist = compiler.compiler_repository.persist_compile

    def _boom(*args: object, **kwargs: object) -> None:
        raise RuntimeError("simulated failure")

    compiler.compiler_repository.persist_compile = _boom
    try:
        with pytest.raises(RuntimeError):
            compiler.compile(harness["snapshot"])
    finally:
        compiler.compiler_repository.persist_compile = original_persist
    run = compiler.compiler_repository.list_runs(harness["snapshot"].snapshot_id)[-1]
    assert run.status is CompileStatus.FAILED
    assert compiler.compiler_repository.get_blocks_for_run(run.run_id) == []
    assert compiler.compiler_repository.get_documents(run.run_id) == []


def test_no_temporary_files_after_compile(harness: dict) -> None:
    harness["compiler"].compile(harness["snapshot"])
    source_dir = harness["mirror"].sources_root / "ai-agent-book"
    leftovers = [
        path
        for path in source_dir.rglob("*")
        if ".tmp" in path.name or ".stage" in path.name or ".tar" in path.name
    ]
    assert not leftovers
