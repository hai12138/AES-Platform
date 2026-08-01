"""S2 acceptance flow: fixed fixture sync, idempotency, immutability, licensing."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from aes_book.errors import LicenseReviewRequiredError
from aes_book.license.detector import ensure_packaging_allowed
from aes_book.mirror import layout
from aes_book.mirror.manager import MirrorManager
from aes_book.model import ChangeKind, SourceStatus, SyncRunStatus
from aes_book.policy import default_ai_agent_book_definition
from aes_book.fixtures import GitFixtureBuilder, build_ai_agent_book_like_fixture
from aes_book.storage.repository import SourceRepository
from aes_storage.engine import build_sqlite_url, open_storage
from aes_storage.migrate import upgrade_to_head


@pytest.fixture
def manager(tmp_path: Path) -> MirrorManager:
    url = build_sqlite_url(tmp_path / "aes.sqlite3")
    upgrade_to_head(url)
    handle = open_storage(url)
    yield MirrorManager(tmp_path / "sources", SourceRepository(handle))
    handle.close()


def test_s2_end_to_end_acceptance(manager: MirrorManager, tmp_path: Path) -> None:
    fixture = build_ai_agent_book_like_fixture(tmp_path / "fixture")
    definition = default_ai_agent_book_definition(
        pinned_branch="main",
        repository_url=str(fixture.root),
    )

    # 1) Fixed fixture sync succeeds and activates.
    first = manager.sync(definition)
    assert first.status is SyncRunStatus.SUCCEEDED
    assert first.activated is True
    assert manager.verify_snapshot(first.snapshot.snapshot_id) is True

    # 2) Repeating the same commit is idempotent.
    duplicate = manager.sync(definition)
    assert duplicate.duplicate is True
    assert duplicate.snapshot.snapshot_id == first.snapshot.snapshot_id

    # 3) A new commit creates a new snapshot and never overwrites the old one.
    fixture.write("book/chapter3.md", "# 第 3 章\n")
    fixture.commit("add chapter 3")
    second = manager.sync(definition)
    assert second.duplicate is False
    assert second.snapshot.commit_sha != first.snapshot.commit_sha
    assert manager.verify_snapshot(first.snapshot.snapshot_id) is True

    # 4) Experiment count is dynamic, never hardcoded.
    fixture.write("chapter3/extra/README.md", "# extra\n")
    fixture.commit("add experiment")
    third = manager.sync(definition)
    assert third.snapshot.experiment_count == 3

    # 5) Source diff is persisted and consumable.
    summary, changes = manager.diff(second.snapshot.snapshot_id, third.snapshot.snapshot_id)
    assert summary.added == 1
    assert changes[0].change_kind is ChangeKind.ADDED

    # 6) Unknown license is never packaged.
    fixture.write("LICENSE", "This is a completely custom license text.\n")
    fixture.commit("custom license")
    unlicensed = manager.sync(definition)
    assert unlicensed.snapshot.license_review_required is True
    assert manager.get_active("ai-agent-book").snapshot_id == third.snapshot.snapshot_id
    manifest = manager.repository.license_for_source_commit(
        "ai-agent-book", unlicensed.snapshot.commit_sha
    )
    with pytest.raises(LicenseReviewRequiredError):
        ensure_packaging_allowed(manifest, context="ai-agent-book")

    # 7) Rollback restores the previous active snapshot.
    rolled = manager.rollback("ai-agent-book")
    assert rolled.snapshot_id == second.snapshot.snapshot_id

    # 8) Governance state is recorded and current.json reflects the pointer.
    definition_row = manager.repository.get_definition("ai-agent-book")
    assert definition_row.status in (SourceStatus.READY, SourceStatus.REVIEW_REQUIRED)
    current = json.loads(
        layout.current_json_path(
            layout.source_root(manager.sources_root, "ai-agent-book")
        ).read_text(encoding="utf-8")
    )
    assert current["snapshot_id"] == rolled.snapshot_id


def test_unknown_license_source_enters_review_required_state(
    manager: MirrorManager, tmp_path: Path
) -> None:
    fixture = GitFixtureBuilder(tmp_path / "fixture")
    fixture.write("book/chapter1.md", "# 1\n")
    fixture.commit("content without license")
    definition = default_ai_agent_book_definition(
        pinned_branch="main",
        repository_url=str(fixture.root),
    )
    result = manager.sync(definition)
    assert result.snapshot.license_review_required is True
    assert manager.repository.get_definition("ai-agent-book").status is SourceStatus.REVIEW_REQUIRED
    assert manager.get_active("ai-agent-book") is None
    # Human review approval allows activation only after explicit force.
    activated = manager.activate(result.snapshot.snapshot_id, force=True)
    assert activated.snapshot_id == result.snapshot.snapshot_id
