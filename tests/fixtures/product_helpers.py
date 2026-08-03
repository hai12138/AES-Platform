"""Shared S13 fixtures: product services, API app and release sources."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from aes_api.app import create_app
from aes_api.release import ArtifactSigner, ReleaseBuilder
from aes_api.security import SessionStore
from aes_api.services import build_product_services
from aes_api.version import PRODUCT_VERSION


def build_product_harness(
    tmp_path: Path,
    *,
    mode: str = "standard",
    web_assets: bool = True,
) -> dict[str, Any]:
    install = tmp_path / "install"
    services = build_product_services(
        install_root=install,
        mode=mode,
        web_assets_dir=(Path(__file__).resolve().parents[2] / "web" / "dist") if web_assets else None,
    )
    session_store = SessionStore()
    app = create_app(services, session_store=session_store, web_assets_dir=services.web_assets_dir)
    # TestClient reports a non-loopback client host; enable test-only loopback trust.
    app.state.allow_test_loopback = True
    return {
        "install_root": install,
        "services": services,
        "app": app,
        "session_store": session_store,
        "web_assets_dir": Path(__file__).resolve().parents[2] / "web" / "dist",
    }


def make_fixture_release(
    tmp_path: Path,
    *,
    version: str = "1.0.1",
    tamper_signature: bool = False,
) -> Path:
    """Build a fixture release source with a manifest + checksums."""
    source = tmp_path / "release-source"
    (source / "backend").mkdir(parents=True)
    (source / "web").mkdir(parents=True)
    (source / "backend" / "app.py").write_text("# fixture backend\n", encoding="utf-8")
    (source / "backend" / "manifest.json").write_text(
        json.dumps({"version": version}), encoding="utf-8"
    )
    (source / "web" / "index.html").write_text("<html>fixture</html>\n", encoding="utf-8")
    files: dict[str, str] = {}
    for rel in ("backend/app.py", "backend/manifest.json", "web/index.html"):
        from aes_api.release import sha256_file

        files[rel] = sha256_file(source / rel)
    manifest = {
        "release_id": "REL-FIXTURE",
        "version": version,
        "channel": "release-candidate",
        "commit": "fixture-commit",
        "artifacts": files,
        "checksums": files,
        "signatures": {},
        "schema_version": 1,
        "minimum_upgrade_version": "1.0.0",
        "maximum_downgrade_version": "1.0.0",
    }
    signer = ArtifactSigner()
    payload = dict(manifest)
    payload.pop("signatures", None)
    manifest["signatures"]["manifest"] = "tampered" if tamper_signature else signer.sign(payload)
    (source / "release-manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    (source / "checksums.json").write_text(
        json.dumps(files, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return source


def build_local_release(
    tmp_path: Path,
    *,
    commit: str = "fixture",
) -> dict[str, Any]:
    repo_root = Path(__file__).resolve().parents[2]
    builder = ReleaseBuilder(dist_root=tmp_path / "dist")
    manifest = builder.build(
        commit=commit,
        backend_bundle=repo_root / "packages" / "aes-api" / "src" / "aes_api",
        web_assets=repo_root / "web" / "dist",
        platform="windows",
        architecture="x86_64",
        runtime_verified=False,
    )
    return {
        "builder": builder,
        "manifest": manifest,
        "artifact_root": tmp_path / "dist" / f"aes-lab-{PRODUCT_VERSION}-windows-x86_64",
    }
