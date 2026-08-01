"""Plugin discovery from trusted directories and entry points."""

from __future__ import annotations

import importlib
import importlib.metadata
import importlib.util
from dataclasses import dataclass
from pathlib import Path
from types import ModuleType
from typing import Any

from aes_core.errors import ErrorCode, PluginError
from aes_core.plugins.metadata import PluginMetadata, metadata_from_mapping

PLUGIN_FILE = "plugin.py"
ENTRY_POINT_GROUP = "aes.plugins"


@dataclass(frozen=True)
class PluginHandle:
    name: str
    metadata: PluginMetadata
    module: ModuleType
    source_dir: Path | None = None


def _load_module(path: Path) -> ModuleType:
    module_name = f"aes_plugin_{path.parent.name}_{abs(hash(str(path))) & 0xFFFFFF}"
    spec = importlib.util.spec_from_file_location(module_name, path)
    if spec is None or spec.loader is None:
        raise PluginError(ErrorCode.PLUGIN_INVALID, f"cannot load plugin module {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _metadata_of(module: ModuleType, *, source: str) -> PluginMetadata:
    raw = getattr(module, "PLUGIN", None)
    if raw is None:
        factory = getattr(module, "metadata", None)
        if callable(factory):
            raw = factory()
    if isinstance(raw, PluginMetadata):
        return raw
    if isinstance(raw, dict):
        return metadata_from_mapping(raw, source=source)
    raise PluginError(
        ErrorCode.PLUGIN_INVALID,
        f"plugin {source} must expose PLUGIN (PluginMetadata) or metadata()",
    )


def discover_plugins(
    plugin_dirs: list[str | Path] | None = None,
    *,
    entry_point_group: str = ENTRY_POINT_GROUP,
) -> list[PluginHandle]:
    """Discover plugins from trusted, user-controlled directories and entry points."""
    handles: list[PluginHandle] = []
    for raw_dir in plugin_dirs or []:
        directory = Path(raw_dir).expanduser()
        if not directory.is_dir():
            continue
        plugin_file = directory / PLUGIN_FILE
        if not plugin_file.exists():
            for child in sorted(directory.iterdir()):
                if child.is_dir() and (child / PLUGIN_FILE).exists():
                    plugin_file = child / PLUGIN_FILE
                    break
        if plugin_file.exists():
            module = _load_module(plugin_file)
            metadata = _metadata_of(module, source=str(plugin_file))
            handles.append(PluginHandle(name=metadata.name, metadata=metadata, module=module, source_dir=plugin_file.parent))
    try:
        discovered = importlib.metadata.entry_points(group=entry_point_group)
    except Exception:
        discovered = ()
    for entry in discovered:
        try:
            module = entry.load()
        except Exception as exc:
            raise PluginError(
                ErrorCode.PLUGIN_INVALID,
                f"failed to load entry point {entry.name}: {exc}",
                cause=exc,
            ) from exc
        metadata = _metadata_of(module, source=entry.name)
        handles.append(PluginHandle(name=metadata.name, metadata=metadata, module=module))
    return handles
