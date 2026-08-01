"""Integration tests for persisted runtime configuration."""

from __future__ import annotations

from pathlib import Path

from aes_storage.config_store import ConfigStore
from aes_storage.engine import build_sqlite_url, open_storage
from aes_storage.migrate import upgrade_to_head


def _store(tmp_path: Path) -> ConfigStore:
    url = build_sqlite_url(tmp_path / "cfg.sqlite3")
    upgrade_to_head(url)
    handle = open_storage(url)
    return ConfigStore(handle.session_factory)


def test_set_get_delete(tmp_path: Path) -> None:
    store = _store(tmp_path)
    assert store.get("missing") is None
    store.set("key.one", "value1")
    assert store.get("key.one") == "value1"
    store.set("key.one", "value2")  # explicit upsert
    assert store.get("key.one") == "value2"
    assert store.delete("key.one") is True
    assert store.get("key.one") is None
    assert store.delete("key.one") is False


def test_get_all_with_scope(tmp_path: Path) -> None:
    store = _store(tmp_path)
    store.set("a", "1", scope="user")
    store.set("b", "2", scope="project")
    assert store.get_all() == {"a": "1", "b": "2"}
    assert store.get_all(scope="user") == {"a": "1"}
