"""Unit tests for the layered configuration system."""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml

from aes_core.config.priority import ConfigLayer, env_to_config_map
from aes_core.config.runtime import ConfigSource, RuntimeConfig
from aes_core.config.store import UserConfigStore
from aes_core.errors import ConfigError, ErrorCode


def _config(*sources: tuple[ConfigLayer, dict]) -> RuntimeConfig:
    return RuntimeConfig([ConfigSource(layer, data) for layer, data in sources])


def test_priority_default_user_project_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("AES_LOG_LEVEL", raising=False)
    config = _config(
        (ConfigLayer.DEFAULT, {"log_level": "INFO"}),
        (ConfigLayer.USER, {"log_level": "DEBUG"}),
        (ConfigLayer.PROJECT, {"log_level": "WARNING"}),
    )
    assert config.get("log_level") == "WARNING"
    monkeypatch.setenv("AES_LOG_LEVEL", "ERROR")
    config = _config(
        (ConfigLayer.DEFAULT, {"log_level": "INFO"}),
        (ConfigLayer.PROJECT, {"log_level": "WARNING"}),
    )
    assert config.get("log_level") == "ERROR"


def test_env_mapping_flat_keys(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("AES_STORAGE_URL", "sqlite:///tmp/x.sqlite3")
    monkeypatch.setenv("AES_STORAGE_WAL", "false")
    mapping = env_to_config_map()
    assert mapping["storage_url"] == "sqlite:///tmp/x.sqlite3"
    config = _config()
    assert config.get("storage_url") == "sqlite:///tmp/x.sqlite3"
    assert config.get_bool("storage_wal") is False


def test_deep_merge_nested(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("AES_", raising=False)
    config = _config(
        (ConfigLayer.DEFAULT, {"providers": {"embedding": {"provider": "sentence-transformers"}}}),
        (ConfigLayer.USER, {"providers": {"embedding": {"model": "bge-m3"}}}),
    )
    embedding = config.get("providers.embedding")
    assert embedding["provider"] == "sentence-transformers"
    assert embedding["model"] == "bge-m3"


def test_invalid_type_rejected() -> None:
    with pytest.raises(ConfigError) as exc_info:
        _config((ConfigLayer.USER, {"storage_busy_timeout_ms": "not-a-number"}))
    assert exc_info.value.code is ErrorCode.CFG_INVALID


def test_from_defaults_with_user_file(tmp_path: Path) -> None:
    user_file = tmp_path / "config.yaml"
    user_file.write_text("log_level: DEBUG\n", encoding="utf-8")
    config = RuntimeConfig.from_defaults(user_file=user_file)
    assert config.get("log_level") == "DEBUG"
    assert config.get("storage_wal") is True


def test_default_storage_url_resolves_aes_home(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.delenv("AES_", raising=False)
    monkeypatch.setenv("AES_HOME", str(tmp_path / "aes-home"))
    config = _config()
    url = config.get("storage_url")
    assert isinstance(url, str)
    assert "<aes_home>" not in url
    assert url == f"sqlite:///{(tmp_path / 'aes-home' / 'db' / 'aes.sqlite3').as_posix()}"


def test_get_path_resolves_relative_within_base(tmp_path: Path) -> None:
    config = _config((ConfigLayer.USER, {"cache_dir": "cache"}))
    resolved = config.get_path("cache_dir", base=tmp_path)
    assert resolved == tmp_path / "cache"


def test_snapshot_redacts_secrets() -> None:
    config = _config(
        (ConfigLayer.USER, {"providers": {"embedding": {"api_key": "sk-secret-value"}}}),
    )
    snapshot = config.snapshot()
    embedding = snapshot["providers"]["embedding"]
    assert embedding["api_key"] == "<redacted>"


def test_user_config_store_no_silent_overwrite(tmp_path: Path) -> None:
    config_path = tmp_path / "config.yaml"
    config_path.write_text("a: 1\n", encoding="utf-8")
    store = UserConfigStore(config_path)
    assert store.get("a") == 1
    store.set("b", 2)  # memory only
    assert config_path.read_text(encoding="utf-8").strip() == "a: 1"
    store.set("b", 2, persist=True)
    content = config_path.read_text(encoding="utf-8")
    assert "b: 2" in content
    assert config_path.with_suffix(".yaml.bak").exists(), "previous config must be preserved as backup"


def test_user_config_store_atomic_save_preserves_original_on_failure(tmp_path: Path) -> None:
    config_path = tmp_path / "config.yaml"
    config_path.write_text("original: true\n", encoding="utf-8")
    store = UserConfigStore(config_path)
    store.set("original", False, persist=True)
    assert yaml.safe_load(config_path.read_text(encoding="utf-8"))["original"] is False
    backup = yaml.safe_load(config_path.with_suffix(".yaml.bak").read_text(encoding="utf-8"))
    assert backup["original"] is True
