"""S8 standard resolution priority tests."""

from __future__ import annotations

from pathlib import Path

import pytest

from aes_validator.errors import ResolutionError
from aes_validator.project_config import (
    ProjectConfig,
    ProjectLock,
    parse_lock_yaml,
    parse_project_yaml,
)
from aes_validator.resolution import StandardResolver
from tests.fixtures.project_helpers import build_audit_harness, write_project


def test_resolution_priority_lock_over_project_over_active(tmp_path: Path) -> None:
    harness = build_audit_harness(tmp_path)
    handle = harness["handle"]
    resolver = StandardResolver(harness["standards_repository"])
    project = write_project(
        tmp_path / "p",
        {
            ".aes/project.yaml": "project_id: p1\nprofiles: [base-agent]\n",
            ".aes/aes.lock": (
                f"standard:\n  release: {harness['release_version']}\n"
                "  snapshot: SNAP-TEST\nprofiles:\n  base-agent: 1.0.0\n"
            ),
        },
    )
    config = parse_project_yaml(project / ".aes" / "project.yaml")
    lock = parse_lock_yaml(project / ".aes" / "aes.lock")
    resolved = resolver.resolve(lock=lock, project_config=config)
    assert resolved.release_version == harness["release_version"]
    assert resolved.profile_ids == ["base-agent"]
    assert resolved.lock_hash
    # 8 seeded rules must be present.
    assert len(resolved.rules) == 8
    handle.close()


def test_resolution_missing_release_errors(tmp_path: Path) -> None:
    harness = build_audit_harness(tmp_path)
    resolver = StandardResolver(harness["standards_repository"])
    with pytest.raises(ResolutionError):
        resolver.resolve(user_release="99.99.99")
    harness["handle"].close()


def test_unknown_profile_errors(tmp_path: Path) -> None:
    harness = build_audit_harness(tmp_path)
    resolver = StandardResolver(harness["standards_repository"])
    with pytest.raises(ResolutionError):
        resolver.resolve(user_profiles=["not-a-profile"])
    harness["handle"].close()


def test_invalid_lock_yaml_errors(tmp_path: Path) -> None:
    project = write_project(
        tmp_path / "p",
        {".aes/aes.lock": "standard: [unclosed\n  bad: yaml"},
    )
    with pytest.raises(ResolutionError):
        parse_lock_yaml(project / ".aes" / "aes.lock")


def test_project_config_parse(tmp_path: Path) -> None:
    project = write_project(
        tmp_path / "p",
        {
            ".aes/project.yaml": (
                "project_id: pid-1\nprofiles: [tool-agent]\n"
                "exclude_paths: [vendor]\nscan_limits:\n  max_files: 100\n"
            )
        },
    )
    config = parse_project_yaml(project / ".aes" / "project.yaml")
    assert config.project_id == "pid-1"
    assert config.profiles == ["tool-agent"]
    assert config.scan_limits == {"max_files": 100}


def test_project_lock_default_empty() -> None:
    assert ProjectLock().standard_release == ""
