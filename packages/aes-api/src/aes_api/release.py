"""Release artifacts, compatibility manifest, SBOM and signing (S13 §21-§31)."""

from __future__ import annotations

import hashlib
import json
import re
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from aes_api.version import (
    ADAPTER_VERSION,
    MCP_SERVER_VERSION,
    PRODUCT_VERSION,
    SCHEMA_VERSION,
    WEB_ASSET_VERSION,
)
from aes_storage.migrate import HEAD_REVISION


def _new_id(prefix: str) -> str:
    return f"{prefix}-" + uuid.uuid4().hex[:12].upper()


def _utcnow() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


class ArtifactSigner:
    """Fixture signature abstraction; real platform signing is out of scope."""

    FIXTURE_KEY = "aes-lab-fixture-test-key"

    def sign(self, payload: dict[str, Any]) -> str:
        canonical = json.dumps(payload, sort_keys=True, ensure_ascii=False)
        digest = hashlib.sha256((canonical + self.FIXTURE_KEY).encode("utf-8")).hexdigest()
        return f"TESTSIG.{digest}"

    def verify(self, payload: dict[str, Any], signature: str) -> bool:
        expected = self.sign(payload)
        return signature == expected


class ReleaseBuilder:
    """Builds a local release artifact bundle with manifest, SBOM and checksums."""

    def __init__(self, *, dist_root: str | Path, signer: ArtifactSigner | None = None) -> None:
        self.dist_root = Path(dist_root)
        self.signer = signer or ArtifactSigner()

    def build(
        self,
        *,
        commit: str,
        backend_bundle: Path,
        web_assets: Path,
        channel: str = "release-candidate",
        platform: str = "windows",
        architecture: str = "x86_64",
        runtime_verified: bool = False,
    ) -> dict[str, Any]:
        release_id = _new_id("REL")
        target = self.dist_root / f"aes-lab-{PRODUCT_VERSION}-{platform}-{architecture}"
        target.mkdir(parents=True, exist_ok=True)
        (target / "backend").mkdir(parents=True, exist_ok=True)
        (target / "web").mkdir(parents=True, exist_ok=True)
        files: dict[str, str] = {}
        for name in ("app.py", "manifest.json"):
            source = backend_bundle / name
            if source.exists():
                shutil_copy(source, target / "backend" / name)
                files[f"backend/{name}"] = sha256_file(target / "backend" / name)
        for asset in sorted(web_assets.rglob("*")):
            if asset.is_file():
                rel = asset.relative_to(web_assets)
                dest = target / "web" / rel
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil_copy(asset, dest)
                files[str(Path("web") / rel)] = sha256_file(dest)
        sbom = self._sbom()
        compatibility = self._compatibility(platform=platform, architecture=architecture, runtime_verified=runtime_verified)
        manifest = {
            "release_id": release_id,
            "version": PRODUCT_VERSION,
            "channel": channel,
            "commit": commit,
            "build_id": _new_id("BID"),
            "built_at": _utcnow(),
            "supported_platforms": [f"{platform}-{architecture}"],
            "artifacts": files,
            "checksums": files,
            "signatures": {},
            "schema_version": SCHEMA_VERSION,
            "minimum_upgrade_version": "1.0.0",
            "maximum_downgrade_version": "1.0.0",
            "bundled_standard_release": "1.0.0",
            "bundled_skill_release": "S10-RELEASE",
            "mcp_server_version": MCP_SERVER_VERSION,
            "adapter_versions": ADAPTER_VERSION,
            "web_asset_hash": sha256_file(target / "web" / "index.html") if (target / "web" / "index.html").exists() else "",
            "compatibility_manifest": compatibility,
            "sbom": sbom,
            "third_party_notices": "THIRD_PARTY_NOTICES.md",
            "migration_range": ["0001", HEAD_REVISION],
            "release_notes": {
                "new": ["local product runtime", "web ui", "backup/restore", "update/rollback"],
                "fixes": [],
                "schema_changes": [HEAD_REVISION],
                "security_changes": [],
                "compatibility_changes": [],
                "known_issues": [
                    "Windows binaries are not Authenticode-signed; SmartScreen or unknown-publisher prompts may appear"
                ],
            },
        }
        unsigned_payload = dict(manifest)
        unsigned_payload.pop("signatures", None)
        manifest["signatures"]["manifest"] = self.signer.sign(unsigned_payload)
        (target / "release-manifest.json").write_text(
            json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        (target / "compatibility-manifest.json").write_text(
            json.dumps(compatibility, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        (target / "sbom.json").write_text(json.dumps(sbom, ensure_ascii=False, indent=2), encoding="utf-8")
        (target / "checksums.json").write_text(
            json.dumps(files, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        return manifest

    def verify(self, manifest_path: Path) -> dict[str, Any]:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        signature = manifest.get("signatures", {}).get("manifest", "")
        payload = dict(manifest)
        payload.pop("signatures", None)
        signature_ok = self.signer.verify(payload, signature)
        checksums_ok = True
        root = manifest_path.parent
        for rel, expected in manifest.get("checksums", {}).items():
            path = root / rel
            if not path.exists() or sha256_file(path) != expected:
                checksums_ok = False
        return {
            "release_id": manifest.get("release_id"),
            "version": manifest.get("version"),
            "signature_ok": signature_ok,
            "checksums_ok": checksums_ok,
            "verified": signature_ok and checksums_ok,
        }

    def _sbom(self) -> dict[str, Any]:
        return {
            "spdx": "SPDX-2.3",
            "product_version": PRODUCT_VERSION,
            "python": self._parse_python_sbom(),
            "node": self._parse_node_sbom(),
        }

    def _parse_python_sbom(self) -> list[dict[str, str]]:
        entries = []
        uv_lock = Path("uv.lock")
        if uv_lock.exists():
            for match in re.finditer(r'name = "([^"]+)"\nversion = "([^"]+)"', uv_lock.read_text(encoding="utf-8")):
                entries.append({"name": match.group(1), "version": match.group(2)})
        return entries

    def _parse_node_sbom(self) -> list[dict[str, str]]:
        package = Path("web/package.json")
        if package.exists():
            data = json.loads(package.read_text(encoding="utf-8"))
            return [
                {"name": name, "version": version}
                for name, version in {**data.get("dependencies", {}), **data.get("devDependencies", {})}.items()
            ]
        return []

    def _compatibility(self, *, platform: str, architecture: str, runtime_verified: bool) -> dict[str, Any]:
        return {
            "product_version": PRODUCT_VERSION,
            "schema_version": SCHEMA_VERSION,
            "standard_release": "1.0.0",
            "skill_release": "S10-RELEASE",
            "mcp_protocol": ["2025-11-25", "2026-07-28"],
            "mcp_sdk": "2.0.0",
            "adapter": ADAPTER_VERSION,
            "host_surface": "fixture-only",
            "platform": platform,
            "architecture": architecture,
            "python_runtime": ">=3.12",
            "sqlite": "bundled",
            "fts": "fts5",
            "vector_store": "local/lancedb",
            "web_asset_version": WEB_ASSET_VERSION,
            "project_lock_range": ">=1.0.0",
            "backup_restore_range": ">=1.0.0",
            "upgrade_path": ["1.0.0"],
            "downgrade_path": ["1.0.0"],
            "runtime_verified": runtime_verified,
            "status": "SUPPORTED" if runtime_verified else "BUILD_CONFIGURED_NOT_RUNTIME_VERIFIED",
            "signing_status": "UNSIGNED_STABLE_BUILD_WITH_PUBLISHED_SHA256",
            "coding_agent_hosts": {
                "claude-code": {"status": "FIXTURE_VERIFIED_ONLY", "verified": []},
                "codex": {"status": "FIXTURE_VERIFIED_ONLY", "verified": []},
                "cursor": {
                    "status": "FIXTURE_VERIFIED_ONLY",
                    "version": "3.12.17",
                    "verified": [
                        "version_resolve",
                        "surface_detection",
                        "integration_plan",
                        "transactional_install",
                        "verify",
                        "uninstall",
                    ],
                    "note": "real CLI version detected; model-backed stages not executed",
                },
                "github-copilot": {"status": "FIXTURE_VERIFIED_ONLY", "verified": []},
                "gemini-cli": {"status": "FIXTURE_VERIFIED_ONLY", "verified": []},
            },
            "windows_verified": "11 x86_64 (local isolated acceptance); 10 x86_64 not verified",
        }


def shutil_copy(source: Path, target: Path) -> None:
    import shutil

    shutil.copy2(source, target)


class LicenseScanner:
    def scan(self, package: str, version: str) -> str:
        known = {
            "mit": "MIT",
            "apache-2.0": "Apache-2.0",
            "bsd-3-clause": "BSD-3-Clause",
        }
        for key, license_name in known.items():
            if key in package.lower():
                return license_name
        return "UNKNOWN"
