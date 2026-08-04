"""Stable Release Hardening: standalone bundle acceptance (fixture checks).

These tests inspect the locally built standalone bundle. They are skipped when
the bundle has not been built (e.g., in a fresh checkout without dist/).
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from aes_api.release import ReleaseBuilder
from aes_api.version import PRODUCT_VERSION

REPO_ROOT = Path(__file__).resolve().parents[2]
BUNDLE = REPO_ROOT / "dist" / "standalone" / f"AES-Lab-{PRODUCT_VERSION}-win-x64"

pytestmark = [
    pytest.mark.skipif(
        not BUNDLE.is_dir(),
        reason="standalone bundle not built (run scripts/package/build_release.ps1)",
    ),
    pytest.mark.acceptance,
]


def _rel(path: Path) -> str:
    return path.relative_to(BUNDLE).as_posix()


def _walk() -> list[Path]:
    return [p for p in BUNDLE.rglob("*") if p.is_file()]


def test_bundle_has_required_top_level_entries() -> None:
    assert (BUNDLE / "aes.exe").is_file()
    assert (BUNDLE / "aes-lab.exe").is_file()
    assert (BUNDLE / "aes-lab-launcher.exe").is_file()
    assert (BUNDLE / "_internal").is_dir()
    assert (BUNDLE / "release-manifest.json").is_file()
    assert (BUNDLE / "compatibility-manifest.json").is_file()
    assert (BUNDLE / "sbom.json").is_file()
    assert (BUNDLE / "checksums.json").is_file()
    assert (BUNDLE / "THIRD_PARTY_NOTICES.md").is_file()
    assert (BUNDLE / "LICENSE").is_file()
    assert (BUNDLE / "NOTICE").is_file()


def test_bundle_has_required_resources() -> None:
    resources_root = BUNDLE / "_internal" / "resources"
    assert (resources_root / "skills").is_dir()
    assert (resources_root / "web" / "index.html").is_file()
    assert (resources_root / "templates" / "projects").is_dir()
    assert (resources_root / "registry" / "workflows").is_dir()
    assert (resources_root / "standards" / "profiles").is_dir()
    assert (resources_root / "standards" / "rules").is_dir()
    assert (resources_root / "licenses" / "THIRD_PARTY_NOTICES.md").is_file()
    skill_files = list((resources_root / "skills").rglob("*.yaml"))
    assert len(skill_files) >= 10
    workflow_files = list((resources_root / "registry" / "workflows").rglob("*.yaml"))
    assert len(workflow_files) >= 10


def test_bundle_contains_migrations_and_runtime_python() -> None:
    versions = list((BUNDLE / "_internal" / "aes_storage" / "migrations" / "versions").glob("*.py"))
    assert len(versions) >= 13
    assert (BUNDLE / "_internal" / "python312.dll").is_file() or list(
        (BUNDLE / "_internal").glob("python3*.dll")
    )


def test_bundle_forbidden_content() -> None:
    forbidden_any_depth = {
        ".env",
        ".git",
        ".pytest_cache",
        "__pycache__",
        "node_modules",
    }
    for path in _walk():
        parts = set(_rel(path).split("/"))
        overlap = parts & forbidden_any_depth
        assert not overlap, f"forbidden entry in bundle: {_rel(path)}"

    allowed_top_level = {
        "_internal",
        "aes.exe",
        "aes-lab.exe",
        "aes-lab-launcher.exe",
        "PORTABLE",
        "release-manifest.json",
        "compatibility-manifest.json",
        "sbom.json",
        "checksums.json",
        "LICENSE",
        "NOTICE",
        "THIRD_PARTY_NOTICES.md",
        "data",
    }
    for entry in BUNDLE.iterdir():
        assert entry.name in allowed_top_level, f"unexpected top-level entry: {entry.name}"


def test_bundle_has_no_workspace_absolute_paths() -> None:
    workspace_marker = str(REPO_ROOT).replace("\\", "/").lower()
    for path in _walk():
        if path.suffix.lower() not in (".py", ".json", ".md", ".yaml", ".yml", ".txt", ".toml"):
            continue
        try:
            content = path.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        if workspace_marker in content.lower():
            pytest.fail(f"workspace absolute path leaked into {_rel(path)}")


def test_bundle_no_secrets_or_credentials() -> None:
    secret_patterns = (
        re.compile(r"BEGIN (RSA |EC |OPENSSH )?PRIVATE KEY"),
        re.compile(r"ghp_[A-Za-z0-9]{20,}"),
        re.compile(r"api_key\s*[:=]\s*['\"]?[A-Za-z0-9_-]{12,}"),
        re.compile(r"password\s*[:=]\s*['\"][A-Za-z0-9_\-!@#$%^&*+./]{6,}['\"]"),
        re.compile(r"\bsk-[A-Za-z0-9]{20,}"),
    )
    for path in _walk():
        if path.suffix.lower() not in (".py", ".json", ".md", ".yaml", ".yml", ".txt", ".toml", ".env"):
            continue
        rel = _rel(path)
        # Only our own content: AES packages, bundled resources, top-level
        # manifests and notices. Third-party library sources are not our
        # credentials and may legitimately contain examples.
        if not (
            rel.startswith("_internal/aes_")
            or rel.startswith("_internal/resources/")
            or "/" not in rel
        ):
            continue
        content = path.read_text(encoding="utf-8", errors="ignore")
        for pattern in secret_patterns:
            if pattern.search(content):
                pytest.fail(f"possible secret/credential pattern {pattern!r} in {_rel(path)}")


def test_release_manifest_verifies_and_matches_files() -> None:
    manifest_path = BUNDLE / "release-manifest.json"
    result = ReleaseBuilder(dist_root=BUNDLE).verify(manifest_path)
    assert result["verified"] is True
    assert result["signature_ok"] is True
    assert result["checksums_ok"] is True
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert manifest["version"] == PRODUCT_VERSION
    assert manifest["runtime"] == "standalone"
    assert manifest["supported_platforms"] == ["windows-x86_64"]


def test_checksums_json_matches_bundle() -> None:
    checksums = json.loads((BUNDLE / "checksums.json").read_text(encoding="utf-8"))
    self_referential = {
        "release-manifest.json",
        "compatibility-manifest.json",
        "sbom.json",
        "checksums.json",
    }
    assert len(checksums) == len(_walk()) - len(self_referential)
    for rel, expected in checksums.items():
        path = BUNDLE / rel
        assert path.is_file(), f"checksum entry missing: {rel}"
        import hashlib

        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        assert digest == expected, f"checksum mismatch: {rel}"


def test_compatibility_manifest_content() -> None:
    compatibility = json.loads((BUNDLE / "compatibility-manifest.json").read_text(encoding="utf-8"))
    assert compatibility["product_version"] == PRODUCT_VERSION
    assert compatibility["platform"] == "windows"
    assert compatibility["architecture"] == "x86_64"
    assert "bundled" in compatibility["python_runtime"]
    assert compatibility["sqlite"] == "bundled"
    assert compatibility["signing_status"] == "UNSIGNED_STABLE_BUILD_WITH_PUBLISHED_SHA256"
    platforms = compatibility["platforms"]["windows-x86_64"]
    assert platforms["clean_environment_status"] == "NOT_EXECUTED"
    assert platforms["overall_status"] == "LIMITED_SUPPORT"
    assert platforms["installer_status"] == "LOCAL_ENV_VERIFIED"
    assert compatibility["windows_clean_environment"]["status"] == "WAIVED_BY_PRODUCT_OWNER"
    for host, value in compatibility["coding_agent_hosts"].items():
        assert value["status"] in ("FIXTURE_VERIFIED_ONLY", "RUNTIME_VERIFIED")


def test_sbom_mentions_python_and_toolchain() -> None:
    sbom = json.loads((BUNDLE / "sbom.json").read_text(encoding="utf-8"))
    assert sbom["spdx"] == "SPDX-2.3"
    assert any(entry["name"] == "fastapi" for entry in sbom["python"])
    assert sbom["toolchain"]["pyinstaller"]["name"] == "PyInstaller"
    assert sbom["toolchain"]["inno_setup"]["name"] == "Inno Setup"


def test_bundle_executables_are_standalone_launchers() -> None:
    for exe in (BUNDLE / "aes.exe", BUNDLE / "aes-lab.exe", BUNDLE / "aes-lab-launcher.exe"):
        header = exe.read_bytes()[:2]
        assert header == b"MZ", f"{exe.name} is not a PE executable"
        assert exe.stat().st_size > 10_000_000


def test_bundle_launcher_is_the_double_click_entry() -> None:
    # The installer shortcuts point at the windowed launcher; it must exist and
    # be a standalone executable.
    launcher = BUNDLE / "aes-lab-launcher.exe"
    assert launcher.is_file()
    assert launcher.read_bytes()[:2] == b"MZ"
