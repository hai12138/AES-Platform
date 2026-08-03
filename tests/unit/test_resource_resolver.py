"""Stable Release Hardening: Runtime Resource Resolver unit tests."""

from __future__ import annotations

import importlib
import sys
from pathlib import Path

import pytest

import aes_core.resources as resources


def test_dev_mode_resolution() -> None:
    assert resources.packaged_mode() is False
    root = resources.resources_root()
    assert (root / "skills").is_dir()
    assert (root / "registry" / "workflows").is_dir()
    assert (root / "templates").is_dir()
    assert resources.web_assets_dir().name == "dist" or (resources.web_assets_dir() / "index.html").exists()


def test_explicit_resource_root_override(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    skills = tmp_path / "skills"
    skills.mkdir(parents=True)
    monkeypatch.setenv(resources.RESOURCE_ROOT_ENV, str(tmp_path))
    assert resources.resources_root() == tmp_path
    assert resources.skills_root() == skills


def test_packaged_mode_uses_bundle_resources(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    # Simulate a PyInstaller onedir bundle: _MEIPASS points at the contents dir
    # which holds resources/ next to the frozen package.
    bundle = tmp_path / "_internal"
    (bundle / "resources" / "skills").mkdir(parents=True)
    (bundle / "resources" / "web").mkdir(parents=True)
    (bundle / "resources" / "templates").mkdir(parents=True)
    (bundle / "resources" / "registry" / "workflows").mkdir(parents=True)
    (bundle / "resources" / "fixtures").mkdir(parents=True)
    (bundle / "resources" / "licenses").mkdir(parents=True)
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "_MEIPASS", str(bundle), raising=False)
    try:
        assert resources.packaged_mode() is True
        assert resources.resources_root() == bundle / "resources"
        assert resources.skills_root() == bundle / "resources" / "skills"
        assert resources.web_assets_dir() == bundle / "resources" / "web"
        assert resources.workflows_root() == bundle / "resources" / "registry" / "workflows"
        assert resources.fixtures_root() == bundle / "resources" / "fixtures"
        assert resources.license_dir() == bundle / "resources" / "licenses"
    finally:
        monkeypatch.delattr(sys, "frozen", raising=False)
        monkeypatch.delattr(sys, "_MEIPASS", raising=False)


def test_packaged_fixtures_fallback_to_tests(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    # In a dev checkout without a resources/fixtures dir, the resolver falls
    # back to tests/fixtures so `aes skills test` keeps working.
    dev = tmp_path / "repo"
    (dev / "tests" / "fixtures").mkdir(parents=True)
    monkeypatch.setenv(resources.RESOURCE_ROOT_ENV, str(dev))
    assert resources.fixtures_root() == dev / "tests" / "fixtures"


def test_module_importable_without_pyinstaller() -> None:
    module = importlib.import_module("aes_core.resources")
    assert callable(module.resources_root)
