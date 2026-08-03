"""Stable Release Hardening: console script entry points (aes / aes-lab)."""

from __future__ import annotations

from importlib import metadata


def test_aes_and_aes_lab_entry_points_registered() -> None:
    scripts = {ep.name: ep.value for ep in metadata.entry_points(group="console_scripts")}
    assert scripts.get("aes") == "aes_cli.cli:app"
    assert scripts.get("aes-lab") == "aes_cli.cli:app"


def test_cli_app_importable() -> None:
    from aes_cli.cli import app

    assert app.info.name == "aes"
