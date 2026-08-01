"""Context handed to plugins at activation."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from aes_core.config.runtime import RuntimeConfig


@dataclass
class PluginContext:
    """Runtime services a plugin may use. Plugins must not import project code."""

    config: RuntimeConfig
    services: dict[str, Any] = None  # type: ignore[assignment]

    def __post_init__(self) -> None:
        if self.services is None:
            self.services = {}
