"""Plugin discovery, metadata and lifecycle."""

from aes_core.plugins.context import PluginContext
from aes_core.plugins.discovery import PluginHandle, discover_plugins
from aes_core.plugins.metadata import PluginMetadata
from aes_core.plugins.registry import PluginRegistry

__all__ = [
    "PluginMetadata",
    "PluginHandle",
    "PluginContext",
    "PluginRegistry",
    "discover_plugins",
]
