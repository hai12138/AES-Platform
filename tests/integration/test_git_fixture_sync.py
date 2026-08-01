"""S2 integration tests: immutable git snapshots, idempotency, diffs, recovery."""

from __future__ import annotations

import shutil
import threading
from pathlib import Path

import pytest

from aes_book.errors import LicenseReviewRequiredError, SnapshotError, SourceError, SyncError
from aes_book.license.detector import ensure_packaging_allowed
from aes_book.mirror import layout
from aes_book.mirror.manager import MirrorManager
from aes_book.model import ChangeKind, SourceStatus, SyncRunStatus
from aes_book.policy import default_ai_agent_book_definition
from aes_book.fixtures import GitFixtureBuilder, build_ai_agent_book_like_fixture
from aes_book.storage.repository import SourceRepository
from aes_core.errors import ErrorCode
from aes_storage.engine import build_sqlite_url, open_storage
from aes_storage.migrate import upgrade_to_head


@pytest.fixture
def storage(tmp_path: Path):
    url = build_sqlite_url(tmp_path / "aes.sqlite3")
    upgrade_to_head(url)
    handle = open_storage(url)
    yield handle
    handle.close()


@pytest.fixture
def manager(tmp_path: Path, storage) -> MirrorManager:
    return MirrorManager(tmp_path / "sources", SourceRepository(storage))


def _definition(fixture: GitFixtureBuilder, **kwargs) -> object:
    return default_ai_agent_book_definition(
        pinned_branch="main",
        repository_url=str(fixture.root),
        **kwargs,
    )


def test_initial_sync_creates_verified_snapshot(
    tmp_path: Path, manager: MirrorManager
) -> None:
    fixture = build_ai_agent_book_like_fixture(tmp_path / "fixture")
    result = manager.sync(_definition(fixture))
    assert result.status is SyncRunStatus.SUCCEEDED
    assert result.duplicate is False
    assert result.activated is True
    snapshot = result.snapshot
    assert snapshot.commit_sha == fixture.head()
    assert snapshot.file_count == 11
    assert snapshot.experiment_count == 2  # dynamic, not hardcoded
    assert snapshot.external_repository_count == 1
    assert snapshot.license_id == "Apache-2.0"
    assert snapshot.license_review_required is False
    assert snapshot.status_file_path == "docs/EXPERIMENT_STATUS.md"
    assert manager.verify_snapshot(snapshot.snapshot_id) is True
    active = manager.get_active("ai-agent-book")
    assert active is not None and active.snapshot_id == snapshot.snapshot_id


def test_duplicate_sync_is_idempotent(manager: MirrorManager, tmp_path: Path) -> None:
    fixture = build_ai_agent_book_like_fixture(tmp_path / "fixture")
    first = manager.sync(_definition(fixture))
    second = manager.sync(_definition(fixture))
    assert second.duplicate is True
    assert second.snapshot.snapshot_id == first.snapshot.snapshot_id
    assert len(manager.list_snapshots("ai-agent-book")) == 1
    assert manager.verify_snapshot(first.snapshot.snapshot_id) is True


def test_new_commit_creates_new_snapshot_without_overwrite(
    manager: MirrorManager, tmp_path: Path
) -> None:
    fixture = build_ai_agent_book_like_fixture(tmp_path / "fixture")
    first = manager.sync(_definition(fixture))
    fixture.write("book/chapter3.md", "# 第 3 章\n")
    sha2 = fixture.commit("add chapter 3")
    second = manager.sync(_definition(fixture))
    assert second.duplicate is False
    assert second.snapshot.commit_sha == sha2
    assert first.snapshot.snapshot_id != second.snapshot.snapshot_id
    # The old snapshot directory still exists unchanged.
    source_dir = layout.source_root(manager.sources_root, "ai-agent-book")
    assert layout.snapshot_dir(source_dir, first.snapshot.commit_sha).exists()
    assert layout.snapshot_dir(source_dir, second.snapshot.commit_sha).exists()
    assert manager.verify_snapshot(first.snapshot.snapshot_id) is True


def test_add_modify_delete_rename_produce_source_diff(
    manager: MirrorManager, tmp_path: Path
) -> None:
    fixture = build_ai_agent_book_like_fixture(tmp_path / "fixture")
    first = manager.sync(_definition(fixture))

    fixture.write("book/chapter3.md", "# 3\n")          # added
    fixture.write("book/chapter1.md", "# 1 modified\n")  # modified
    fixture.remove("book/chapter2.md")                   # deleted
    fixture.commit("change set")
    second = manager.sync(_definition(fixture))

    summary, changes = manager.diff(first.snapshot.snapshot_id, second.snapshot.snapshot_id)
    kinds = {change.change_kind for change in changes}
    assert kinds == {ChangeKind.ADDED, ChangeKind.MODIFIED, ChangeKind.DELETED}
    assert summary.added == 1
    assert summary.modified == 1
    assert summary.deleted == 1

    fixture.move("book/chapter3.md", "book/chapter3-renamed.md")
    fixture.commit("rename")
    third = manager.sync(_definition(fixture))
    summary3, changes3 = manager.diff(second.snapshot.snapshot_id, third.snapshot.snapshot_id)
    assert summary3.renamed == 1
    assert changes3[0].change_kind is ChangeKind.RENAMED
    assert changes3[0].from_rel_path == "book/chapter3.md"


def test_license_change_is_detected_in_diff(manager: MirrorManager, tmp_path: Path) -> None:
    fixture = build_ai_agent_book_like_fixture(tmp_path / "fixture")
    first = manager.sync(_definition(fixture))
    fixture.write(
        "LICENSE",
        "MIT License\n\nPermission is hereby granted, free of charge, to any person...\n",
    )
    fixture.commit("switch license")
    second = manager.sync(_definition(fixture))
    assert second.snapshot.license_id == "MIT"
    summary, _changes = manager.diff(first.snapshot.snapshot_id, second.snapshot.snapshot_id)
    assert summary.license_changed is True


def test_missing_license_blocks_activation_and_packaging(
    manager: MirrorManager, tmp_path: Path
) -> None:
    fixture = GitFixtureBuilder(tmp_path / "fixture")
    fixture.write("book/chapter1.md", "# 1\n")
    fixture.write("docs/EXPERIMENT_STATUS.md", "| 实验 | 状态 |\n| --- | --- |\n")
    fixture.commit("no license")
    result = manager.sync(_definition(fixture))
    assert result.snapshot.license_review_required is True
    assert result.activated is False
    assert manager.get_active("ai-agent-book") is None
    definition = manager.repository.get_definition("ai-agent-book")
    assert definition.status is SourceStatus.REVIEW_REQUIRED
    with pytest.raises(LicenseReviewRequiredError):
        manager.activate(result.snapshot.snapshot_id)
    with pytest.raises(LicenseReviewRequiredError):
        ensure_packaging_allowed(
            manager.repository.license_for_source_commit(
                "ai-agent-book", result.snapshot.commit_sha
            ),
            context="ai-agent-book",
        )


def test_external_references_registered_with_pinned_sha(
    manager: MirrorManager, tmp_path: Path
) -> None:
    fixture = build_ai_agent_book_like_fixture(tmp_path / "fixture")
    result = manager.sync(_definition(fixture))
    refs = manager.repository.external_references(result.snapshot.snapshot_id)
    assert len(refs) == 1
    assert refs[0].repository_url == "https://github.com/example/ext-repo.git"
    assert refs[0].commit_sha == "0123456789abcdef0123456789abcdef01234567"
    assert refs[0].license_review_required is True


def test_corrupted_repo_fails_with_structured_error(
    manager: MirrorManager, tmp_path: Path
) -> None:
    fixture = build_ai_agent_book_like_fixture(tmp_path / "fixture")
    first = manager.sync(_definition(fixture))
    # Corrupt the repository by removing its object store (rename, not delete,
    # so read-only git objects do not block the test).
    objects_dir = fixture.root / ".git" / "objects"
    objects_dir.rename(fixture.root / ".git" / "objects.corrupt")
    with pytest.raises(SourceError):
        manager.sync(_definition(fixture))
    definition = manager.repository.get_definition("ai-agent-book")
    assert definition.status is SourceStatus.FAILED
    assert definition.last_error is not None
    assert "error_code" in definition.last_error
    run = manager.repository.latest_sync_run("ai-agent-book")
    assert run.status == SyncRunStatus.FAILED.value
    assert run.error is not None
    # The old snapshot remains intact and usable.
    assert manager.verify_snapshot(first.snapshot.snapshot_id) is True
    assert manager.get_active("ai-agent-book") is not None
    # No half-built staging leftovers.
    snapshots = layout.snapshots_dir(layout.source_root(manager.sources_root, "ai-agent-book"))
    assert not list(snapshots.glob(".staging-*"))


def test_interrupted_snapshot_is_recovered_from_disk(
    tmp_path: Path, storage
) -> None:
    fixture = build_ai_agent_book_like_fixture(tmp_path / "fixture")
    first_manager = MirrorManager(tmp_path / "sources-a", SourceRepository(storage))
    first = first_manager.sync(_definition(fixture))

    # A crash after the atomic rename but before DB commit leaves the final dir
    # with metadata but no rows. A fresh manager must recover it.
    second_url = build_sqlite_url(tmp_path / "recovered.sqlite3")
    upgrade_to_head(second_url)
    second_handle = open_storage(second_url)
    try:
        second_manager = MirrorManager(tmp_path / "sources-b", SourceRepository(second_handle))
        src_snapshot_dir = layout.snapshot_dir(
            layout.source_root(first_manager.sources_root, "ai-agent-book"),
            first.snapshot.commit_sha,
        )
        dest_snapshot_dir = layout.snapshot_dir(
            layout.source_root(second_manager.sources_root, "ai-agent-book"),
            first.snapshot.commit_sha,
        )
        shutil.copytree(src_snapshot_dir, dest_snapshot_dir)
        recovered = second_manager.sync(_definition(fixture))
        assert recovered.duplicate is False
        assert recovered.snapshot.snapshot_id == first.snapshot.snapshot_id
        assert second_manager.verify_snapshot(recovered.snapshot.snapshot_id) is True
        assert second_manager.repository.get_snapshot(recovered.snapshot.snapshot_id) is not None
    finally:
        second_handle.close()


def test_invalid_pinned_commit_rejected(manager: MirrorManager, tmp_path: Path) -> None:
    fixture = build_ai_agent_book_like_fixture(tmp_path / "fixture")
    definition = default_ai_agent_book_definition(
        pinned_commit="f" * 40,
        repository_url=str(fixture.root),
    )
    with pytest.raises((SnapshotError, SyncError)):
        manager.sync(definition)
    run = manager.repository.latest_sync_run("ai-agent-book")
    assert run is not None and run.status == SyncRunStatus.FAILED.value


def test_tampered_snapshot_detected(manager: MirrorManager, tmp_path: Path) -> None:
    fixture = build_ai_agent_book_like_fixture(tmp_path / "fixture")
    first = manager.sync(_definition(fixture))
    snapshot_dir = layout.snapshot_dir(
        layout.source_root(manager.sources_root, "ai-agent-book"),
        first.snapshot.commit_sha,
    )
    target = snapshot_dir / "files" / "book" / "chapter1.md"
    target.write_text("# tampered\n", encoding="utf-8")
    assert manager.verify_snapshot(first.snapshot.snapshot_id) is False
    with pytest.raises(SnapshotError) as exc_info:
        manager.sync(_definition(fixture))
    assert exc_info.value.code is ErrorCode.SNAPSHOT_INTEGRITY


def test_pinned_commit_is_immune_to_branch_moves(manager: MirrorManager, tmp_path: Path) -> None:
    fixture = build_ai_agent_book_like_fixture(tmp_path / "fixture")
    sha1 = fixture.head()
    definition = default_ai_agent_book_definition(
        pinned_commit=sha1,
        repository_url=str(fixture.root),
    )
    first = manager.sync(definition)
    fixture.write("book/chapter3.md", "# 3\n")
    fixture.commit("move main forward")
    second = manager.sync(definition)
    assert second.duplicate is True
    assert second.snapshot.commit_sha == sha1


def test_concurrent_sync_is_serialized(manager: MirrorManager, tmp_path: Path) -> None:
    fixture = build_ai_agent_book_like_fixture(tmp_path / "fixture")
    barrier = threading.Barrier(2)
    results: list[object] = []
    errors: list[BaseException] = []

    def _sync() -> None:
        try:
            barrier.wait(timeout=30)
            results.append(manager.sync(_definition(fixture)))
        except BaseException as exc:  # noqa: BLE001
            errors.append(exc)

    threads = [threading.Thread(target=_sync) for _ in range(2)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=120)
    assert not errors, errors
    assert len(results) == 2
    assert all(result.status is SyncRunStatus.SUCCEEDED for result in results)
    snapshot_ids = {result.snapshot.snapshot_id for result in results}
    assert len(snapshot_ids) == 1
    assert len(manager.list_snapshots("ai-agent-book")) == 1


def test_activate_and_rollback_swap_statuses(manager: MirrorManager, tmp_path: Path) -> None:
    fixture = build_ai_agent_book_like_fixture(tmp_path / "fixture")
    first = manager.sync(_definition(fixture))
    fixture.write("book/chapter3.md", "# 3\n")
    fixture.commit("second")
    second = manager.sync(_definition(fixture))
    assert manager.get_active("ai-agent-book").snapshot_id == second.snapshot.snapshot_id
    rolled = manager.rollback("ai-agent-book")
    assert rolled.snapshot_id == first.snapshot.snapshot_id
    assert manager.get_active("ai-agent-book").snapshot_id == first.snapshot.snapshot_id
    reactivated = manager.activate(second.snapshot.snapshot_id)
    assert reactivated.snapshot_id == second.snapshot.snapshot_id


def test_current_json_reflects_active_pointer(manager: MirrorManager, tmp_path: Path) -> None:
    fixture = build_ai_agent_book_like_fixture(tmp_path / "fixture")
    first = manager.sync(_definition(fixture))
    current = layout.current_json_path(
        layout.source_root(manager.sources_root, "ai-agent-book")
    )
    import json

    data = json.loads(current.read_text(encoding="utf-8"))
    assert data["snapshot_id"] == first.snapshot.snapshot_id
    assert data["commit_sha"] == first.snapshot.commit_sha
