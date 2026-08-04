"""Emit release manifests for the standalone AES Lab bundle (Stable Hardening).

Writes into the bundle root:
* release-manifest.json  (with fixture signature, consistent with ReleaseBuilder)
* compatibility-manifest.json
* sbom.json
* checksums.json
* THIRD_PARTY_NOTICES.md / LICENSE / NOTICE (copied from the repository)
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import subprocess
import uuid
from datetime import datetime, timezone
from pathlib import Path

from aes_api.release import ArtifactSigner
from aes_api.version import (
    ADAPTER_VERSION,
    MCP_SERVER_VERSION,
    PRODUCT_VERSION,
    SCHEMA_VERSION,
    WEB_ASSET_VERSION,
)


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


def _all_files(root: Path) -> dict[str, str]:
    files: dict[str, str] = {}
    for path in sorted(root.rglob("*")):
        if path.is_file():
            rel = path.relative_to(root).as_posix()
            files[rel] = sha256_file(path)
    return files


def _python_sbom() -> list[dict[str, str]]:
    entries: list[dict[str, str]] = []
    lock = Path("uv.lock")
    if lock.exists():
        for match in re.finditer(r'name = "([^"]+)"\nversion = "([^"]+)"', lock.read_text(encoding="utf-8")):
            entries.append({"name": match.group(1), "version": match.group(2)})
    return entries


def _node_sbom() -> list[dict[str, str]]:
    package = Path("web/package.json")
    if package.exists():
        data = json.loads(package.read_text(encoding="utf-8"))
        return [
            {"name": name, "version": version}
            for name, version in {**data.get("dependencies", {}), **data.get("devDependencies", {})}.items()
        ]
    return []


def _compatibility(*, runtime_verified: bool) -> dict[str, object]:
    windows_status = (
        "SUPPORTED"
        if runtime_verified
        else "LIMITED_SUPPORT"
    )
    return {
        "product_version": PRODUCT_VERSION,
        "schema_version": SCHEMA_VERSION,
        "standard_release": "1.0.0",
        "skill_release": "S10-RELEASE",
        "mcp_protocol": ["2025-11-25", "2026-07-28"],
        "mcp_sdk": "2.0.0",
        "adapter": ADAPTER_VERSION,
        "host_surface": "fixture-only",
        "platform": "windows",
        "architecture": "x86_64",
        "python_runtime": "bundled 3.12 (PyInstaller onedir)",
        "sqlite": "bundled",
        "fts": "fts5",
        "vector_store": "local/lancedb",
        "web_asset_version": WEB_ASSET_VERSION,
        "project_lock_range": ">=1.0.0",
        "backup_restore_range": ">=1.0.0",
        "upgrade_path": ["1.0.0"],
        "downgrade_path": ["1.0.0"],
        "runtime_verified": runtime_verified,
        "status": windows_status,
        "signing_status": "UNSIGNED_STABLE_BUILD_WITH_PUBLISHED_SHA256",
        "platforms": {
            "windows-x86_64": {
                "packaging_status": "BUILD_VERIFIED",
                "installer_status": "LOCAL_ENV_VERIFIED",
                "portable_status": "LOCAL_ENV_VERIFIED",
                "clean_environment_status": "NOT_EXECUTED",
                "overall_status": "LIMITED_SUPPORT",
            }
        },
        "windows_clean_environment": {
            "status": "WAIVED_BY_PRODUCT_OWNER",
            "executed": False,
            "passed": False,
            "reason": (
                "Product owner explicitly chose to skip clean Windows 11 VM "
                "validation for this release."
            ),
        },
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
        "windows_verified": (
            "11 x86_64 local isolated + installer lifecycle acceptance only; "
            "clean Windows 11 environment validation NOT_EXECUTED (waived by "
            "product owner)"
        ),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("bundle", type=Path, help="standalone bundle directory")
    parser.add_argument("--commit", default="HEAD")
    parser.add_argument("--channel", default="stable-candidate")
    parser.add_argument("--runtime-verified", action="store_true")
    args = parser.parse_args()

    bundle = args.bundle.resolve()
    repo_root = Path(__file__).resolve().parents[2]
    signer = ArtifactSigner()
    for name in ("LICENSE", "NOTICE", "THIRD_PARTY_NOTICES.md"):
        source = repo_root / name
        if source.exists():
            shutil.copy2(source, bundle / name)

    # The four manifests are self-referential; keep them out of the checksum
    # listing (same convention as aes_api.release.ReleaseBuilder).
    _manifest_names = {
        "release-manifest.json",
        "compatibility-manifest.json",
        "sbom.json",
        "checksums.json",
    }
    files = {
        rel: digest
        for rel, digest in _all_files(bundle).items()
        if rel not in _manifest_names
    }
    web_index = bundle / "_internal" / "resources" / "web" / "index.html"

    commit = args.commit
    if commit == "HEAD":
        result = subprocess.run(
            ["git", "rev-parse", "HEAD"], capture_output=True, text=True, encoding="utf-8", check=False
        )
        if result.returncode == 0:
            commit = result.stdout.strip()

    compatibility = _compatibility(runtime_verified=args.runtime_verified)
    sbom = {
        "spdx": "SPDX-2.3",
        "product_version": PRODUCT_VERSION,
        "python": _python_sbom(),
        "node": _node_sbom(),
        "toolchain": {
            "python": {"name": "CPython", "version": "3.12.7"},
            "pyinstaller": {"name": "PyInstaller", "version": "6.21.0"},
            "inno_setup": {"name": "Inno Setup", "version": "6.7.3"},
        },
    }
    manifest = {
        "release_id": _new_id("REL"),
        "version": PRODUCT_VERSION,
        "channel": args.channel,
        "commit": commit,
        "build_id": _new_id("BID"),
        "built_at": _utcnow(),
        "supported_platforms": ["windows-x86_64"],
        "runtime": "standalone",
        "packaging": "PyInstaller onedir + Inno Setup installer + portable zip",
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
        "web_asset_hash": sha256_file(web_index) if web_index.exists() else "",
        "compatibility_manifest": compatibility,
        "sbom": sbom,
        "third_party_notices": "THIRD_PARTY_NOTICES.md",
        "migration_range": ["0001", "0013"],
        "release_notes": {
            "new": [
                "standalone Windows runtime (no Python/Node/uv/Docker required)",
                "user-level installer with custom install/data directories",
                "portable mode",
            ],
            "fixes": [
                "aes ui stop now terminates the running server process",
                "aes ui status reflects a running instance across processes",
            ],
            "schema_changes": [],
            "security_changes": [],
            "compatibility_changes": [],
            "known_issues": [
                "Windows binaries are not Authenticode-signed; SmartScreen or unknown-publisher prompts may appear"
            ],
        },
    }
    unsigned = dict(manifest)
    unsigned.pop("signatures", None)
    manifest["signatures"]["manifest"] = signer.sign(unsigned)

    (bundle / "release-manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    (bundle / "compatibility-manifest.json").write_text(
        json.dumps(compatibility, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    (bundle / "sbom.json").write_text(json.dumps(sbom, ensure_ascii=False, indent=2), encoding="utf-8")
    (bundle / "checksums.json").write_text(json.dumps(files, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"manifest emitted for {bundle}")
    print(f"  release_id={manifest['release_id']} commit={commit} files={len(files)}")


if __name__ == "__main__":
    main()
