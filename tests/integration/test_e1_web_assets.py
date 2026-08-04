"""S13 E1: web static assets serving, SPA fallback and 404 behaviour."""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from tests.fixtures.product_helpers import build_product_harness

REPO_ROOT = Path(__file__).resolve().parents[2]
WEB_DIST = REPO_ROOT / "web" / "dist"

pytestmark = [
    pytest.mark.skipif(
        not (WEB_DIST / "index.html").exists(),
        reason="web/dist not built (run the frontend build first)",
    ),
]


def _css_file() -> str:
    files = list((WEB_DIST / "assets").glob("*.css"))
    assert files, "web/dist must contain a built .css file"
    return files[0].name


def _js_file() -> str:
    files = list((WEB_DIST / "assets").glob("*.js"))
    assert files, "web/dist must contain a built .js file"
    return files[0].name


@pytest.fixture(scope="module")
def harness(tmp_path_factory: pytest.TempPathFactory):
    root = tmp_path_factory.mktemp("e1-web")
    return build_product_harness(root)


@pytest.fixture(scope="module")
def client(harness):
    with TestClient(harness["app"]) as test_client:
        yield test_client


def test_index_served_with_html_and_csp(client) -> None:
    response = client.get("/")
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/html")
    assert "AES Lab" in response.text
    csp = response.headers.get("content-security-policy", "")
    assert "default-src 'self'" in csp


def test_js_asset_served(client) -> None:
    response = client.get(f"/assets/{_js_file()}")
    assert response.status_code == 200
    assert "javascript" in response.headers["content-type"] or "text/plain" in response.headers["content-type"]


def test_css_asset_served(client) -> None:
    response = client.get(f"/assets/{_css_file()}")
    assert response.status_code == 200
    assert "text/css" in response.headers["content-type"]


def test_client_route_spa_fallback(client) -> None:
    for route in ("/guide", "/diagnostics", "/some/client/route"):
        response = client.get(route)
        assert response.status_code == 200
        assert response.headers["content-type"].startswith("text/html")


def test_missing_static_asset_returns_404_not_spa(client) -> None:
    response = client.get("/assets/does-not-exist.js")
    assert response.status_code == 404
    assert "not found" in response.json().get("detail", "").lower() or response.json().get("error")


def test_api_path_not_fallback(client) -> None:
    # Unknown API routes must 404/401, never serve index.html.
    response = client.get("/api/v1/does-not-exist")
    assert response.status_code != 200
    assert "text/html" not in response.headers.get("content-type", "")
