"""Stable Release Hardening: Runtime Resource Resolver unit tests."""

from __future__ import annotations

import importlib
import sys
from pathlib import Path

import pytest

import aes_core.resources as resources


def test_dev_mode_resolution(monkeypatch: pytest.MonkeyPatch) -> None:
    # Never let ambient env overrides redirect the dev-mode resolution.
    monkeypatch.delenv(resources.RESOURCE_ROOT_ENV, raising=False)
    monkeypatch.delenv(resources.WEB_ASSETS_ENV, raising=False)
    assert resources.packaged_mode() is False
    root = resources.resources_root()
    assert (root / "skills").is_dir()
    assert (root / "registry" / "workflows").is_dir()
    assert (root / "templates").is_dir()
    # Dev mode resolves to the Vite *output* directory only (never the source
    # web/), so the check is skipped when the frontend has not been built.
    if (resources.repo_root_dev() / "web" / "dist" / "index.html").exists():
        assert resources.web_assets_dir().name == "dist"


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


# ---------------------------------------------------------------- resolve_web_dist_path (E1)


def test_resolve_web_dist_path_dev_repo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    # Dev checkout: repo_root/web/dist holds index.html.
    repo = tmp_path / "repo"
    (repo / "web" / "dist").mkdir(parents=True)
    (repo / "web" / "dist" / "index.html").write_text("<html></html>", encoding="utf-8")
    monkeypatch.setattr(resources, "repo_root_dev", lambda: repo)
    assert resources.resolve_web_dist_path() == repo / "web" / "dist"


def test_resolve_web_dist_path_override_wins(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    override = tmp_path / "custom-web"
    override.mkdir(parents=True)
    (override / "index.html").write_text("<html></html>", encoding="utf-8")
    monkeypatch.setenv(resources.WEB_ASSETS_ENV, str(override))
    assert resources.resolve_web_dist_path() == override


def test_resolve_web_dist_path_packaged_contents_layout(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # PyInstaller spec ships the *contents* of web/dist under resources/web.
    bundle = tmp_path / "_internal"
    (bundle / "resources" / "web").mkdir(parents=True)
    (bundle / "resources" / "web" / "index.html").write_text("<html></html>", encoding="utf-8")
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "_MEIPASS", str(bundle), raising=False)
    try:
        assert resources.resolve_web_dist_path() == bundle / "resources" / "web"
    finally:
        monkeypatch.delattr(sys, "frozen", raising=False)
        monkeypatch.delattr(sys, "_MEIPASS", raising=False)


def test_resolve_web_dist_path_packaged_nested_dist(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Also accept a nested resources/web/dist layout.
    bundle = tmp_path / "_internal"
    (bundle / "resources" / "web" / "dist").mkdir(parents=True)
    (bundle / "resources" / "web" / "dist" / "index.html").write_text(
        "<html></html>", encoding="utf-8"
    )
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "_MEIPASS", str(bundle), raising=False)
    try:
        assert resources.resolve_web_dist_path() == bundle / "resources" / "web" / "dist"
    finally:
        monkeypatch.delattr(sys, "frozen", raising=False)
        monkeypatch.delattr(sys, "_MEIPASS", raising=False)


def test_resolve_web_dist_path_missing_returns_best_guess(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # When the build is incomplete the resolver returns the packaged layout so
    # callers can produce a precise "web assets missing" error.
    bundle = tmp_path / "_internal"
    (bundle / "resources").mkdir(parents=True)
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "_MEIPASS", str(bundle), raising=False)
    try:
        result = resources.resolve_web_dist_path()
        assert result == bundle / "resources" / "web"
        assert not (result / "index.html").exists()
    finally:
        monkeypatch.delattr(sys, "frozen", raising=False)
        monkeypatch.delattr(sys, "_MEIPASS", raising=False)
