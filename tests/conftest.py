"""Shared fixtures for the whole test suite."""

from __future__ import annotations

from pathlib import Path

import pytest


@pytest.fixture(scope="session")
def repo_root() -> Path:
    """Repository root (D:/product/AES-Platform)."""
    return Path(__file__).resolve().parents[1]
