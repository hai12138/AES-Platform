"""S1 end-to-end acceptance flow."""

from __future__ import annotations

from pathlib import Path

from aes_core.config.priority import ConfigLayer
from aes_core.config.runtime import ConfigSource, RuntimeConfig
from aes_core.config.store import UserConfigStore
from aes_core.events.bus import EventBus
from aes_core.providers.base import EmbeddingProvider, ProviderCapability, ProviderContext
from aes_core.providers.registry import ProviderRegistry
from aes_storage.backup import BackupManager
from aes_storage.config_store import ConfigStore
from aes_storage.engine import build_sqlite_url, open_storage
from aes_storage.migrate import upgrade_to_head


class _Embed(EmbeddingProvider):
    name = "acceptance-embed"

    def __init__(self) -> None:
        self.ready = False

    def initialize(self, context: ProviderContext) -> None:
        self.ready = True

    def close(self) -> None:
        self.ready = False

    def embed_texts(self, texts: list[str], *, batch_size: int = 32) -> list[list[float]]:
        return [[0.0] * 2 for _ in texts]

    def embed_query(self, query: str) -> list[float]:
        return [0.0] * 2


def test_s1_end_to_end_flow(tmp_path: Path) -> None:
    aes_home = tmp_path / "aes-home"
    aes_home.mkdir()
    db_path = aes_home / "db" / "aes.sqlite3"
    url = build_sqlite_url(db_path)

    # 1. Config: user file + layered priority
    user_file = aes_home / "config.yaml"
    user_file.write_text(f"storage_url: {url}\nlog_level: WARNING\n", encoding="utf-8")
    store = UserConfigStore(user_file)
    assert store.get("storage_url") == url
    config = RuntimeConfig(
        [
            ConfigSource(ConfigLayer.DEFAULT, {"log_level": "INFO", "storage_url": "sqlite:///unused"}),
            ConfigSource(ConfigLayer.USER, store.as_dict()),
        ]
    )
    assert config.get("storage_url") == url
    assert config.get("log_level") == "WARNING"

    # 2. Storage: migrate, open, verify version, persist config
    upgrade_to_head(url)
    handle = open_storage(url)
    assert handle.schema_version == 1
    cfg_store = ConfigStore(handle.session_factory)
    cfg_store.set("acceptance.flag", "done")
    assert cfg_store.get("acceptance.flag") == "done"

    # 3. Events
    bus = EventBus()
    seen: list[str] = []

    @bus.subscribe("acceptance.step")
    def on_step(event) -> None:  # noqa: ANN001
        seen.append(event.payload["step"])

    report = bus.publish("acceptance.step", payload={"step": "events"})
    assert report.failed == 0
    assert seen == ["events"]

    # 4. Providers
    registry = ProviderRegistry()
    embed = _Embed()
    registry.register(embed)
    registry.initialize_all(ProviderContext(config=config))
    assert registry.available(ProviderCapability.EMBEDDING) is True
    assert embed.embed_query("hello") == [0.0, 0.0]

    # 5. Backup + verify + restore
    handle.close()
    manager = BackupManager(aes_home / "backups")
    record = manager.create_backup(db_path, label="acceptance")
    assert manager.verify(record) is True
    handle = open_storage(url)
    cfg_store = ConfigStore(handle.session_factory)
    cfg_store.set("acceptance.flag", "changed")
    handle.close()
    manager.restore(record, target_db_path=db_path)
    handle = open_storage(url)
    cfg_store = ConfigStore(handle.session_factory)
    assert cfg_store.get("acceptance.flag") == "done"

    # 6. Cleanup
    registry.close_all()
    bus.close()
    handle.close()
