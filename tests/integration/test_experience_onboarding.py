"""S13 Experience: first-run onboarding + demo project materialization."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from tests.fixtures.product_helpers import build_product_harness


@pytest.fixture()
def harness(tmp_path: Path):
    return build_product_harness(tmp_path / "install")


@pytest.fixture()
def client(harness):
    with TestClient(harness["app"]) as test_client:
        test_client.post("/api/v1/session/bootstrap", headers={"Origin": "http://testserver"}, json={})
        yield test_client


@pytest.fixture()
def authed(client):
    csrf = client.cookies.get("aes_csrf", "")

    def post(path: str, payload: dict):
        return client.post(path, json=payload, headers={"x-csrf-token": csrf, "Origin": "http://testserver"})

    def get(path: str):
        return client.get(path)

    return {"post": post, "get": get}


def test_onboarding_needed_after_setup_with_no_projects(authed) -> None:
    authed["post"]("/api/v1/setup/run", {})
    status = authed["get"]("/api/v1/experience/onboarding").json()["onboarding"]
    assert status["needed"] is True
    assert status["completed_run"] is False
    keys = [step["key"] for step in status["steps"]]
    assert keys == ["env", "agent", "provider", "project", "task"]


def test_create_demo_project_materializes_and_imports(authed, harness) -> None:
    authed["post"]("/api/v1/setup/run", {})
    created = authed["post"]("/api/v1/experience/demo-project", {}).json()["project"]
    assert created["project_id"]
    # The demo files were materialized in the user WORKSPACE (outside the AES
    # data dir) so the project is importable and auditable.
    demo_root = harness["services"].dirs.workspace / "experience-demo"
    assert (demo_root / "src" / "aes_demo" / "client.py").exists()
    assert (demo_root / "tests" / "test_client.py").exists()
    # The demo client intentionally lacks an explicit timeout.
    client_text = (demo_root / "src" / "aes_demo" / "client.py").read_text(encoding="utf-8")
    assert "timeout=" not in client_text
    # Onboarding now shows a project exists.
    status = authed["get"]("/api/v1/experience/onboarding").json()["onboarding"]
    assert status["project_count"] >= 1
    project_step = next(s for s in status["steps"] if s["key"] == "project")
    assert project_step["done"] is True


def test_dismiss_onboarding_persists(authed) -> None:
    authed["post"]("/api/v1/setup/run", {})
    result = authed["post"]("/api/v1/experience/onboarding/dismiss", {}).json()
    assert result["dismissed"] is True
    status = authed["get"]("/api/v1/experience/onboarding").json()["onboarding"]
    assert status["dismissed"] is True
    assert status["needed"] is False


def test_onboarding_schema_is_brand_neutral(authed) -> None:
    authed["post"]("/api/v1/setup/run", {})
    body = json.dumps(authed["get"]("/api/v1/experience/onboarding").json(), ensure_ascii=False).lower()
    # The onboarding guide is brand-neutral: no hardcoded provider/host names.
    for brand in ("claude", "mimo", "deepseek", "codex", "cursor"):
        assert brand not in body
