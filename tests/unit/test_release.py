"""S13 unit tests: release manifest, SBOM, compatibility and signing."""

from __future__ import annotations

import json
from pathlib import Path

from aes_api.release import ArtifactSigner, LicenseScanner, ReleaseBuilder, sha256_file
from aes_api.version import PRODUCT_VERSION


def test_signer_roundtrip() -> None:
    signer = ArtifactSigner()
    payload = {"version": "1.0.0"}
    signature = signer.sign(payload)
    assert signer.verify(payload, signature) is True
    assert signer.verify({"version": "1.0.1"}, signature) is False


def test_release_build_and_verify(tmp_path: Path) -> None:
    web = tmp_path / "web"
    web.mkdir()
    (web / "index.html").write_text("<html>ok</html>", encoding="utf-8")
    backend = tmp_path / "backend"
    backend.mkdir()
    (backend / "app.py").write_text("# app", encoding="utf-8")
    (backend / "manifest.json").write_text("{}", encoding="utf-8")
    builder = ReleaseBuilder(dist_root=tmp_path / "dist")
    manifest = builder.build(
        commit="abc123",
        backend_bundle=backend,
        web_assets=web,
        platform="windows",
        architecture="x86_64",
    )
    assert manifest["version"] == PRODUCT_VERSION
    assert manifest["signatures"]["manifest"].startswith("TESTSIG.")
    assert manifest["sbom"]["spdx"] == "SPDX-2.3"
    assert manifest["compatibility_manifest"]["status"] == "BUILD_CONFIGURED_NOT_RUNTIME_VERIFIED"
    artifact = tmp_path / "dist" / f"aes-lab-{PRODUCT_VERSION}-windows-x86_64"
    assert (artifact / "release-manifest.json").exists()
    assert (artifact / "checksums.json").exists()
    assert (artifact / "sbom.json").exists()
    verified = builder.verify(artifact / "release-manifest.json")
    assert verified["verified"] is True


def test_release_verify_detects_tampering(tmp_path: Path) -> None:
    web = tmp_path / "web"
    web.mkdir()
    (web / "index.html").write_text("x", encoding="utf-8")
    backend = tmp_path / "backend"
    backend.mkdir()
    (backend / "app.py").write_text("# app", encoding="utf-8")
    (backend / "manifest.json").write_text("{}", encoding="utf-8")
    builder = ReleaseBuilder(dist_root=tmp_path / "dist")
    builder.build(commit="abc", backend_bundle=backend, web_assets=web)
    artifact = tmp_path / "dist" / f"aes-lab-{PRODUCT_VERSION}-windows-x86_64"
    (artifact / "web" / "index.html").write_text("tampered", encoding="utf-8")
    verified = builder.verify(artifact / "release-manifest.json")
    assert verified["verified"] is False
    assert verified["checksums_ok"] is False


def test_license_scanner() -> None:
    scanner = LicenseScanner()
    assert scanner.scan("mit-license", "1.0") == "MIT"
    assert scanner.scan("unknown-package", "1.0") == "UNKNOWN"


def test_sha256_file_stable(tmp_path: Path) -> None:
    path = tmp_path / "a.bin"
    path.write_bytes(b"data")
    assert sha256_file(path) == sha256_file(path)
