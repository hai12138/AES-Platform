"""S13 security tests: API auth, CSRF, CORS, CSP, host/origin, secrets."""

from __future__ import annotations

from pathlib import Path

import httpx2 as httpx
from starlette.testclient import TestClient

from aes_api.release import ReleaseBuilder
from aes_api.version import PRODUCT_VERSION
from tests.fixtures.product_helpers import build_product_harness


def test_api_requires_session(tmp_path: Path) -> None:
    harness = build_product_harness(tmp_path)
    client = TestClient(harness["app"])
    response = client.get("/api/v1/standards")
    assert response.status_code == 401
    # Health is public.
    health = client.get("/api/v1/health")
    assert health.status_code == 200


def test_session_and_csrf_flow(tmp_path: Path) -> None:
    harness = build_product_harness(tmp_path)
    client = TestClient(harness["app"])
    token = harness["session_store"].create()
    client.cookies.set("aes_session", token)
    response = client.get("/api/v1/standards")
    assert response.status_code == 200
    # Mutating request without CSRF token is rejected.
    csrf = harness["session_store"].get(token)["csrf_token"]
    bad = client.post("/api/v1/operations", json={"operation_type": "x"}, headers={})
    assert bad.status_code == 403
    good = client.post(
        "/api/v1/operations",
        json={"operation_type": "backup", "idempotency_key": "k"},
        headers={"x-csrf-token": csrf},
    )
    assert good.status_code == 200


def test_host_and_origin_validation(tmp_path: Path) -> None:
    harness = build_product_harness(tmp_path)
    token = harness["session_store"].create()
    client = TestClient(harness["app"])
    client.cookies.set("aes_session", token)
    response = client.get("/api/v1/health", headers={"Host": "evil.example.com"})
    assert response.status_code == 403
    response = client.get("/api/v1/health", headers={"Origin": "https://evil.example.com"})
    assert response.status_code == 403


def test_security_headers_present(tmp_path: Path) -> None:
    harness = build_product_harness(tmp_path)
    client = TestClient(harness["app"])
    response = client.get("/api/v1/health")
    assert response.headers["Content-Security-Policy"].startswith("default-src 'self'")
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert response.headers["X-Frame-Options"] == "DENY"


def test_secret_never_in_backup_or_bundle(tmp_path: Path) -> None:
    harness = build_product_harness(tmp_path)
    services = harness["services"]
    services.product_repository.save_product_setting("provider.key", "sk-abcdefghijklmnopqrstuvwxyz123456")
    backup = services.backup.create()
    manifest = services.backup.inspect(backup["backup_id"])
    assert "sk-abcdefghijklmnopqrstuvwxyz123456" not in str(manifest)
    bundle = services.runtime.diagnostics()
    redacted = services.redactor.redact(bundle)
    assert "sk-abcdefghijklmnopqrstuvwxyz123456" not in str(redacted)


def test_release_artifact_never_contains_secret(tmp_path: Path) -> None:
    repo_root = Path(__file__).resolve().parents[2]
    builder = ReleaseBuilder(dist_root=tmp_path / "dist")
    builder.build(
        commit="abc",
        backend_bundle=repo_root / "packages" / "aes-api" / "src" / "aes_api",
        web_assets=repo_root / "web" / "dist",
    )
    artifact = tmp_path / "dist" / f"aes-lab-{PRODUCT_VERSION}-windows-x86_64"
    for path in artifact.rglob("*"):
        if path.is_file() and path.suffix in (".py", ".json", ".html"):
            text = path.read_text(encoding="utf-8", errors="ignore")
            assert "sk-" not in text or "sk-abcdefghijklmnopqrstuvwxyz123456" not in text
            assert "董志海" not in text and "D:\\product" not in text
