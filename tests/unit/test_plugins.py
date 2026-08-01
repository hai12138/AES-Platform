"""Unit tests for plugin discovery, registration and lifecycle."""

from __future__ import annotations

from pathlib import Path

import pytest

from aes_core.config.runtime import RuntimeConfig
from aes_core.errors import ErrorCode, PluginError
from aes_core.plugins.context import PluginContext
from aes_core.plugins.discovery import discover_plugins
from aes_core.plugins.metadata import PluginMetadata
from aes_core.plugins.registry import PluginRegistry

PLUGIN_SOURCE = '''
from aes_core.plugins.metadata import PluginMetadata

PLUGIN = PluginMetadata(name="demo-plugin", version="1.0.0", description="demo", provides=["demo"])
events = []

def activate(context):
    events.append("activate")

def deactivate():
    events.append("deactivate")
'''

BROKEN_PLUGIN_SOURCE = "value = 1  # no PLUGIN metadata\n"

FAILING_PLUGIN_SOURCE = '''
from aes_core.plugins.metadata import PluginMetadata

PLUGIN = PluginMetadata(name="failing-plugin", version="1.0.0", provides=["fail"])

def activate(context):
    raise RuntimeError("activation boom")
'''


def _write_plugin(tmp_path: Path, name: str, source: str) -> Path:
    plugin_dir = tmp_path / name
    plugin_dir.mkdir()
    (plugin_dir / "plugin.py").write_text(source, encoding="utf-8")
    return plugin_dir


def test_discover_and_activate(tmp_path: Path) -> None:
    plugin_dir = _write_plugin(tmp_path, "demo", PLUGIN_SOURCE)
    handles = discover_plugins([plugin_dir])
    assert len(handles) == 1
    assert handles[0].name == "demo-plugin"
    registry = PluginRegistry()
    registry.register_all(handles)
    context = PluginContext(config=RuntimeConfig())
    registry.activate_all(context)
    assert registry.active() == ["demo-plugin"]
    assert handles[0].module.events == ["activate"]
    registry.deactivate_all()
    assert handles[0].module.events == ["activate", "deactivate"]


def test_duplicate_registration_conflict(tmp_path: Path) -> None:
    plugin_dir = _write_plugin(tmp_path, "demo", PLUGIN_SOURCE)
    handles = discover_plugins([plugin_dir])
    registry = PluginRegistry()
    registry.register(handles[0])
    with pytest.raises(PluginError) as exc_info:
        registry.register(handles[0])
    assert exc_info.value.code is ErrorCode.PLUGIN_CONFLICT


def test_invalid_plugin_rejected(tmp_path: Path) -> None:
    plugin_dir = _write_plugin(tmp_path, "broken", BROKEN_PLUGIN_SOURCE)
    with pytest.raises(PluginError) as exc_info:
        discover_plugins([plugin_dir])
    assert exc_info.value.code is ErrorCode.PLUGIN_INVALID


def test_activation_failure_deactivates_all(tmp_path: Path) -> None:
    demo_dir = _write_plugin(tmp_path, "demo", PLUGIN_SOURCE)
    fail_dir = _write_plugin(tmp_path, "failing", FAILING_PLUGIN_SOURCE)
    registry = PluginRegistry()
    registry.register_all(discover_plugins([demo_dir, fail_dir]))
    context = PluginContext(config=RuntimeConfig())
    with pytest.raises(PluginError) as exc_info:
        registry.activate_all(context)
    assert exc_info.value.code is ErrorCode.PLUGIN_ACTIVATION_FAILED
    assert registry.active() == []
    demo_handle = registry.get("demo-plugin")
    assert "deactivate" in demo_handle.module.events


def test_metadata_validation_rejects_bad_version() -> None:
    with pytest.raises(ValueError):
        PluginMetadata(name="bad", version="latest")
