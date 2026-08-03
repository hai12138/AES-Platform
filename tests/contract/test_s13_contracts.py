"""S13 public contract tests: CLI groups and OpenAPI schema."""

from __future__ import annotations

import json

from jsonschema import Draft202012Validator
from typer.testing import CliRunner


def test_cli_has_s13_command_groups(tmp_path, monkeypatch) -> None:
    home = tmp_path / "aes-home"
    home.mkdir()
    monkeypatch.setenv("AES_HOME", str(home))
    runner = CliRunner()
    from aes_cli.cli import app

    result = runner.invoke(app, ["--help"])
    assert result.exit_code == 0
    for group in ("setup", "ui", "system", "backup", "update", "release", "install", "uninstall"):
        assert group in result.output


def test_openapi_schema_valid(tmp_path: Path) -> None:
    from tests.fixtures.product_helpers import build_product_harness

    harness = build_product_harness(tmp_path)
    client = __import__("starlette.testclient", fromlist=["TestClient"]).TestClient(harness["app"])
    _bootstrap(client)
    openapi = client.get("/api/openapi.json").json()
    Draft202012Validator.check_schema(openapi)
    paths = openapi["paths"]
    assert "/api/v1/health" in paths
    assert "/api/v1/system/info" in paths
    assert "/api/v1/dashboard" in paths
    assert "/api/v1/standards" in paths
    assert "/api/v1/backups" in paths
    assert "/api/v1/operations" in paths
    assert "/api/v1/updates/apply" in paths
    assert json.dumps(openapi, ensure_ascii=False)


def test_openapi_snapshot_contract(tmp_path: Path) -> None:
    from tests.fixtures.product_helpers import build_product_harness

    harness = build_product_harness(tmp_path)
    client = __import__("starlette.testclient", fromlist=["TestClient"]).TestClient(harness["app"])
    _bootstrap(client)
    openapi = client.get("/api/openapi.json").json()
    schema_names = set(openapi.get("components", {}).get("schemas", {}))
    assert schema_names >= {"HealthResponse", "Paginated"}
    from aes_api.version import PRODUCT_VERSION

    assert openapi["info"]["version"] == PRODUCT_VERSION
    # API versioning contract: every business route lives under /api/v1/.
    for path in openapi["paths"]:
        if path.startswith("/api/") and not path.startswith(("/api/v1/", "/api/docs", "/api/openapi.json")):
            raise AssertionError(f"route outside /api/v1/: {path}")


def _bootstrap(client) -> None:
    response = client.post(
        "/api/v1/session/bootstrap",
        json={},
        headers={"Origin": "http://testserver", "Host": "testserver"},
    )
    assert response.status_code == 200, response.text
