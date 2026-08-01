"""Optional real-network ai-agent-book integration test.

Defaults to skipped (pytest `-m "not network"`). Enable explicitly with
`uv run pytest tests/network -m network` after setting:
  AES_AI_AGENT_BOOK_URL   (repository URL, pinned via env)
  AES_AI_AGENT_BOOK_COMMIT (full 40-hex commit to sync)
Network failures are reported as environment errors (skip), never as product
logic failures. No script inside the repository is ever executed.
"""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from aes_book.mirror.manager import MirrorManager
from aes_book.policy import default_ai_agent_book_definition
from aes_book.storage.repository import SourceRepository
from aes_book.util.git import GitRunner
from aes_core.errors import AesError
from aes_storage.engine import build_sqlite_url, open_storage
from aes_storage.migrate import upgrade_to_head


pytestmark = pytest.mark.network


def test_ai_agent_book_network_sync(tmp_path: Path) -> None:
    url = os.environ.get("AES_AI_AGENT_BOOK_URL")
    commit = os.environ.get("AES_AI_AGENT_BOOK_COMMIT")
    if not url or not commit:
        pytest.skip(
            "network test disabled: set AES_AI_AGENT_BOOK_URL and "
            "AES_AI_AGENT_BOOK_COMMIT to enable"
        )
    db_url = build_sqlite_url(tmp_path / "net.sqlite3")
    upgrade_to_head(db_url)
    handle = open_storage(db_url)
    try:
        manager = MirrorManager(
            tmp_path / "sources",
            SourceRepository(handle),
            runner=GitRunner(timeout=300.0),
        )
        definition = default_ai_agent_book_definition(
            pinned_commit=commit,
            repository_url=url,
        )
        try:
            result = manager.sync(definition)
        except AesError as exc:
            if "timeout" in exc.message or "network" in exc.message.lower():
                pytest.skip(f"network environment unavailable: {exc}")
            raise
        assert result.snapshot.commit_sha == commit
        assert manager.verify_snapshot(result.snapshot.snapshot_id) is True
        assert result.snapshot.experiment_count > 0
    finally:
        handle.close()
