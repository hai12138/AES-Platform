"""Security tests: no silent overwrite and secret redaction."""

from __future__ import annotations

import io
import json
from pathlib import Path

import pytest

from aes_core.config.priority import ConfigLayer
from aes_core.config.runtime import ConfigSource, RuntimeConfig
from aes_core.config.store import UserConfigStore
from aes_core.logging.structured import configure_logging, get_logger


def test_no_silent_overwrite_user_config(tmp_path: Path) -> None:
    config_path = tmp_path / "config.yaml"
    config_path.write_text("log_level: INFO\n", encoding="utf-8")
    store = UserConfigStore(config_path)
    # Reading must never change the file.
    _ = store.as_dict()
    assert config_path.read_text(encoding="utf-8").strip() == "log_level: INFO"
    # Memory-only set must not touch disk.
    store.set("log_level", "DEBUG")
    assert config_path.read_text(encoding="utf-8").strip() == "log_level: INFO"
    # Explicit persist writes atomically and preserves a backup.
    store.set("log_level", "DEBUG", persist=True)
    assert "log_level: DEBUG" in config_path.read_text(encoding="utf-8")
    backup = config_path.with_suffix(".yaml.bak")
    assert backup.exists()
    assert "log_level: INFO" in backup.read_text(encoding="utf-8")


def test_secrets_never_logged() -> None:
    buffer = io.StringIO()
    configure_logging(level="INFO", fmt="json", stream=buffer)
    config = RuntimeConfig(
        [
            ConfigSource(
                ConfigLayer.USER,
                {"providers": {"embedding": {"api_key": "sk-very-secret", "model": "bge-m3"}}},
            )
        ]
    )
    logger = get_logger("tests.security")
    logger.event("config_loaded", config=config.snapshot())
    payload = buffer.getvalue()
    assert "sk-very-secret" not in payload
    record = json.loads(payload.strip())
    assert record["config"]["providers"]["embedding"]["api_key"] == "<redacted>"


def test_env_override_does_not_touch_user_file(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("AES_LOG_LEVEL", "ERROR")
    config_path = tmp_path / "config.yaml"
    config_path.write_text("log_level: INFO\n", encoding="utf-8")
    store = UserConfigStore(config_path)
    config = RuntimeConfig(
        [ConfigSource(ConfigLayer.DEFAULT, {"log_level": "INFO"}), ConfigSource(ConfigLayer.USER, store.as_dict())]
    )
    assert config.get("log_level") == "ERROR"
    assert config_path.read_text(encoding="utf-8").strip() == "log_level: INFO"
