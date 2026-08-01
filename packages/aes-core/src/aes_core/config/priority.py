"""Config layer priority and environment mapping."""

from __future__ import annotations

import os
from enum import IntEnum

ENV_PREFIX = "AES_"


class ConfigLayer(IntEnum):
    DEFAULT = 0
    USER = 10
    PROJECT = 20
    ENV = 30


def _env_home_override() -> str | None:
    return os.environ.get("AES_HOME")


def env_to_config_map(prefix: str = ENV_PREFIX) -> dict[str, object]:
    """Map AES_* environment variables to flat config keys.

    AES_STORAGE_URL -> storage_url; AES_LOG_LEVEL -> log_level.
    Env overrides apply to scalar keys; structured keys (plugin_dirs,
    providers) are configured through config files.
    """
    result: dict[str, object] = {}
    for raw_key, value in os.environ.items():
        if not raw_key.startswith(prefix):
            continue
        rest = raw_key[len(prefix) :].lower()
        if not rest:
            continue
        result[rest] = value
    return result
