"""RC2 security tests: public SPA shell, protected API, bootstrap, CSRF, lifecycle."""

from __future__ import annotations

from pathlib import Path

from starlette.testclient import TestClient

from aes_api.security import CSRF_COOKIE, SESSION_COOKIE
from tests.fixtures.product_helpers import build_product_harness


def _client(harness) -> TestClient:
    return TestClient(harness["app"])


def _bootstrap(client: TestClient) -> None:
    response = client.post(
        "/api/v1/session/bootstrap",
        json={},
        headers={"Origin": "http://testserver", "Host": "testserver"},
    )
    assert response.status_code == 200, response.text


def _csrf(client: TestClient) -> str:
    return client.cookies.get(CSRF_COOKIE, "")


# ---- static entry --------------------------------------------------------


def test_public_spa_shell(tmp_path: Path) -> None:
    harness = build_product_harness(tmp_path)
    client = _client(harness)
    response = client.get("/")
    assert response.status_code == 200
    assert '<div id="root">' in response.text
    assert "Content-Security-Policy" in response.headers
    assert client.get("/index.html").status_code == 200
    asset = list((harness["web_assets_dir"] / "assets").glob("*.js"))
    if asset:
        assert client.get(f"/assets/{asset[0].name}").status_code == 200
    assert client.get("/assets/does-not-exist.js").status_code == 404


def test_static_path_traversal_blocked(tmp_path: Path) -> None:
    harness = build_product_harness(tmp_path)
    client = _client(harness)
    # Encoded traversal must never expose files outside the web root.
    for path in ("/assets/%2e%2e/pyproject.toml", "/%2e%2e/pyproject.toml", "/assets/..%2fpyproject.toml"):
        response = client.get(path)
        assert response.status_code in (400, 404, 403), path
    # Client-side path normalization may turn "/assets/../x" into "/x";
    # in that case the SPA shell must be returned, never the real file.
    normalized = client.get("/assets/../pyproject.toml")
    if normalized.status_code == 200:
        assert '<div id="root">' in normalized.text
        assert "project]" not in normalized.text and "[project]" not in normalized.text


def test_api_paths_never_enter_spa_fallback(tmp_path: Path) -> None:
    harness = build_product_harness(tmp_path)
    client = _client(harness)
    _bootstrap(client)
    response = client.get("/api/v1/definitely-not-a-route")
    assert response.status_code == 404
    assert "text/html" not in response.headers.get("content-type", "")


def test_no_directory_listing(tmp_path: Path) -> None:
    harness = build_product_harness(tmp_path)
    client = _client(harness)
    response = client.get("/assets/")
    assert response.status_code in (404, 403)


# ---- API protection ------------------------------------------------------


def test_api_protected_without_session(tmp_path: Path) -> None:
    harness = build_product_harness(tmp_path)
    client = _client(harness)
    assert client.get("/api/v1/standards").status_code == 401
    assert client.post("/api/v1/operations", json={}).status_code == 401
    assert client.get("/api/openapi.json").status_code == 401


def test_diagnostics_and_settings_protected(tmp_path: Path) -> None:
    harness = build_product_harness(tmp_path)
    client = _client(harness)
    assert client.get("/api/v1/settings").status_code == 401
    assert client.get("/api/v1/diagnostics").status_code == 401
    assert client.get("/api/v1/backups").status_code == 401


# ---- bootstrap -----------------------------------------------------------


def test_bootstrap_success_sets_secure_cookies(tmp_path: Path) -> None:
    harness = build_product_harness(tmp_path)
    client = _client(harness)
    response = client.post(
        "/api/v1/session/bootstrap",
        json={},
        headers={"Origin": "http://testserver", "Host": "testserver"},
    )
    assert response.status_code == 200
    session_cookie = client.cookies.get(SESSION_COOKIE, "")
    csrf_cookie = client.cookies.get(CSRF_COOKIE, "")
    assert session_cookie and csrf_cookie
    assert session_cookie != csrf_cookie
    set_cookie = response.headers.get("set-cookie", "")
    assert f"{SESSION_COOKIE}=" in set_cookie
    assert "HttpOnly" in set_cookie
    assert "SameSite=strict" in set_cookie
    assert "Path=/" in set_cookie
    assert f"{CSRF_COOKIE}=" in set_cookie
    response = client.get("/api/v1/standards")
    assert response.status_code == 200


def test_bootstrap_rejects_non_loopback_origin(tmp_path: Path) -> None:
    harness = build_product_harness(tmp_path)
    client = _client(harness)
    response = client.post(
        "/api/v1/session/bootstrap",
        json={},
        headers={"Origin": "https://evil.example.com", "Host": "testserver"},
    )
    assert response.status_code == 403


def test_bootstrap_rejects_null_or_missing_origin(tmp_path: Path) -> None:
    harness = build_product_harness(tmp_path)
    client = _client(harness)
    assert client.post("/api/v1/session/bootstrap", json={}, headers={"Origin": "null"}).status_code == 403
    assert client.post("/api/v1/session/bootstrap", json={}).status_code == 403


def test_bootstrap_rejects_bad_host(tmp_path: Path) -> None:
    harness = build_product_harness(tmp_path)
    client = _client(harness)
    response = client.post(
        "/api/v1/session/bootstrap",
        json={},
        headers={"Origin": "http://evil.example.com", "Host": "evil.example.com"},
    )
    assert response.status_code == 403


def test_bootstrap_rejects_cross_site_fetch(tmp_path: Path) -> None:
    harness = build_product_harness(tmp_path)
    client = _client(harness)
    response = client.post(
        "/api/v1/session/bootstrap",
        json={},
        headers={"Origin": "http://testserver", "Host": "testserver", "Sec-Fetch-Site": "cross-site"},
    )
    assert response.status_code == 403


def test_bootstrap_rate_limited(tmp_path: Path) -> None:
    harness = build_product_harness(tmp_path)
    client = _client(harness)
    statuses = []
    for _ in range(12):
        response = client.post(
            "/api/v1/session/bootstrap",
            json={},
            headers={"Origin": "http://testserver", "Host": "testserver"},
        )
        statuses.append(response.status_code)
    assert 429 in statuses


def test_bootstrap_does_not_leak_token(tmp_path: Path) -> None:
    harness = build_product_harness(tmp_path)
    client = _client(harness)
    response = client.post(
        "/api/v1/session/bootstrap",
        json={},
        headers={"Origin": "http://testserver", "Host": "testserver"},
    )
    body = response.text
    assert SESSION_COOKIE not in body
    assert "token" not in body.lower()


def test_bootstrap_extra_not_public(tmp_path: Path) -> None:
    harness = build_product_harness(tmp_path)
    client = _client(harness)
    response = client.post("/api/v1/session/bootstrap-extra", json={})
    assert response.status_code == 401


# ---- CSRF ----------------------------------------------------------------


def test_csrf_flow(tmp_path: Path) -> None:
    harness = build_product_harness(tmp_path)
    client = _client(harness)
    _bootstrap(client)
    csrf = _csrf(client)
    assert client.post("/api/v1/operations", json={"operation_type": "x"}).status_code == 403
    bad = client.post(
        "/api/v1/operations",
        json={"operation_type": "x"},
        headers={"x-csrf-token": "wrong"},
    )
    assert bad.status_code == 403
    good = client.post(
        "/api/v1/operations",
        json={"operation_type": "backup", "idempotency_key": "k"},
        headers={"x-csrf-token": csrf},
    )
    assert good.status_code == 200


def test_csrf_bound_to_session(tmp_path: Path) -> None:
    harness = build_product_harness(tmp_path)
    client_a = _client(harness)
    client_b = _client(harness)
    _bootstrap(client_a)
    _bootstrap(client_b)
    token_a = _csrf(client_a)
    response = client_b.post(
        "/api/v1/operations",
        json={"operation_type": "x", "idempotency_key": "k2"},
        headers={"x-csrf-token": token_a},
    )
    assert response.status_code == 403


def test_get_does_not_mutate(tmp_path: Path) -> None:
    harness = build_product_harness(tmp_path)
    client = _client(harness)
    _bootstrap(client)
    before = len(harness["services"].operations.list())
    client.get("/api/v1/operations")
    assert len(harness["services"].operations.list()) == before


# ---- lifecycle -----------------------------------------------------------


def test_fresh_setup_to_dashboard_flow(tmp_path: Path) -> None:
    harness = build_product_harness(tmp_path)
    client = _client(harness)
    # Fresh browser: GET / works without a session.
    assert client.get("/").status_code == 200
    assert client.get("/api/v1/standards").status_code == 401
    _bootstrap(client)
    assert client.get("/api/v1/standards").status_code == 200
    assert client.get("/api/v1/setup/status").status_code == 200
    assert client.get("/api/v1/dashboard").status_code == 200


def test_session_expiry_rebootstrap(tmp_path: Path) -> None:
    harness = build_product_harness(tmp_path)
    client = _client(harness)
    _bootstrap(client)
    session = client.cookies.get(SESSION_COOKIE, "")
    harness["session_store"].revoke(session)
    assert client.get("/api/v1/standards").status_code == 401
    _bootstrap(client)
    assert client.get("/api/v1/standards").status_code == 200
