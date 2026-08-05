"""S13 E3: generic host/provider/task API coverage (real service layer).

Runs the offline combos (FixtureAgentHost + Deterministic, CommandAgentHost +
Deterministic) against the real harness. Provider connection test uses a local
mock server (no paid model calls). The Fixture/Command hosts are never reported
as a real Claude Code gate.
"""

from __future__ import annotations

import json
import shutil
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from tests.fixtures.product_helpers import build_product_harness

REPO_ROOT = Path(__file__).resolve().parents[2]
DEMO = REPO_ROOT / "examples" / "aes-demo-project"


@pytest.fixture()
def harness(tmp_path: Path):
    return build_product_harness(tmp_path / "install")


@pytest.fixture()
def client(harness):
    with TestClient(harness["app"]) as test_client:
        test_client.post(
            "/api/v1/session/bootstrap", headers={"Origin": "http://testserver"}, json={}
        )
        yield test_client


@pytest.fixture()
def authed(client):
    csrf = client.cookies.get("aes_csrf", "")

    def post(path: str, payload: dict):
        return client.post(
            path, json=payload, headers={"x-csrf-token": csrf, "Origin": "http://testserver"}
        )

    def get(path: str):
        return client.get(path)

    return {"post": post, "get": get, "client": client}


@pytest.fixture()
def imported(harness, authed, tmp_path: Path) -> str:
    authed["post"]("/api/v1/setup/run", {})
    demo = tmp_path / "demo"
    shutil.copytree(DEMO, demo)
    project = authed["post"]("/api/v1/projects/import", {"path": str(demo)}).json()["project"]
    return project["project_id"]


def _wait_run(client, run_id: str, timeout: int = 90) -> dict:
    deadline = time.time() + timeout
    while time.time() < deadline:
        run = client.get(f"/api/v1/e3/runs/{run_id}").json()["run"]
        if run["status"] in ("COMPLETED", "FAILED", "CANCELLED", "POLICY_VIOLATION",
                             "BUDGET_EXHAUSTED", "REVIEW_FAILED", "APPROVED", "REJECTED"):
            return run
        time.sleep(1)
    raise AssertionError("run did not finish in time")


def _make_profile(authed, *, host: str = "command", provider: str = "deterministic") -> str:
    profile = authed["post"](
        "/api/v1/e3/execution-profiles",
        {"name": f"{host}+{provider}", "host_type": host, "provider_type": provider, "model": "deterministic"},
    ).json()["profile"]
    return profile["profile_id"]


def _create_approve_run(authed, project_id: str, profile_id: str) -> tuple[str, str]:
    task = authed["post"](
        "/api/v1/e3/tasks",
        {"project_id": project_id, "title": "E3 task", "goal": "add timeouts and tests"},
    ).json()["task"]
    plan = authed["post"](f"/api/v1/e3/tasks/{task['task_id']}/plan", {"execution_profile_id": profile_id}).json()["plan"]
    authed["post"](f"/api/v1/e3/tasks/{task['task_id']}/plan/{plan['plan_id']}/approve", {})
    run = authed["post"](f"/api/v1/e3/tasks/{task['task_id']}/run", {"execution_profile_id": profile_id}).json()["run"]
    return task["task_id"], run["run_id"]


# ---------------------------------------------------------------- registry


def test_host_and_provider_registry(authed) -> None:
    hosts = authed["get"]("/api/v1/e3/hosts").json()["hosts"]
    host_types = {h["host_type"] for h in hosts}
    assert {"fixture", "command", "claude-code"} <= host_types
    providers = authed["get"]("/api/v1/e3/providers").json()["providers"]
    assert {"deterministic", "openai-compatible"} <= {p["provider_type"] for p in providers}
    profiles = authed["get"]("/api/v1/e3/profiles").json()["profiles"]
    profile_ids = {p["profile_id"] for p in profiles}
    assert {"xiaomi-mimo", "custom-openai", "deterministic"} <= profile_ids


def test_host_detect_command(authed) -> None:
    host = authed["post"]("/api/v1/e3/hosts/command/detect", {}).json()["host"]
    assert host["detected"] is True
    assert host["host_type"] == "command"


def test_execution_profile_creation(authed) -> None:
    profile = authed["post"](
        "/api/v1/e3/execution-profiles",
        {"name": "Command + Deterministic", "host_type": "command", "provider_type": "deterministic"},
    ).json()["profile"]
    assert profile["provider_control_mode"] in ("AES_MANAGED", "HOST_MANAGED")
    listed = authed["get"]("/api/v1/e3/execution-profiles").json()["profiles"]
    assert any(p["profile_id"] == profile["profile_id"] for p in listed)


# ------------------------------------------------------------ offline combos


def test_command_host_deterministic_lifecycle(authed, imported) -> None:
    profile_id = _make_profile(authed, host="command", provider="deterministic")
    task_id, run_id = _create_approve_run(authed, imported, profile_id)
    finished = _wait_run(authed["client"], run_id)
    assert finished["status"] == "COMPLETED"
    assert finished["host_type"] == "command"
    assert finished["model_request_count"] >= 1
    assert "client.py" in " ".join(finished["diff_summary"].get("changed_files", []))
    assert "timeout=" in finished["diff"]
    assert finished["test_results"] and finished["test_results"][0]["exit_code"] == 0
    assert finished["review"]["status"] == "PASS"


def test_fixture_host_deterministic_lifecycle(authed, imported) -> None:
    profile_id = _make_profile(authed, host="fixture", provider="deterministic")
    _task_id, run_id = _create_approve_run(authed, imported, profile_id)
    finished = _wait_run(authed["client"], run_id)
    assert finished["status"] == "COMPLETED"
    assert finished["host_type"] == "fixture"


def test_unapproved_plan_blocks_execution(authed, imported) -> None:
    profile_id = _make_profile(authed)
    task = authed["post"](
        "/api/v1/e3/tasks", {"project_id": imported, "title": "blocked", "goal": "goal"}
    ).json()["task"]
    authed["post"](f"/api/v1/e3/tasks/{task['task_id']}/plan", {"execution_profile_id": profile_id})
    resp = authed["post"](f"/api/v1/e3/tasks/{task['task_id']}/run", {"execution_profile_id": profile_id})
    assert resp.status_code == 409
    assert resp.json()["code"] == "PLAN_NOT_APPROVED"


def test_generic_event_categories(authed, imported) -> None:
    profile_id = _make_profile(authed)
    _task_id, run_id = _create_approve_run(authed, imported, profile_id)
    finished = _wait_run(authed["client"], run_id)
    categories = {e["category"] for e in finished["events"]}
    # Generic event protocol: no host-specific categories.
    assert categories <= {"HOST", "MODEL", "SYSTEM", "TEST", "DIFF", "REVIEW", "POLICY", "COMMAND", "FILE", "PLAN"}


# ---------------------------------------------------------------- provider


def test_provider_connection_mock_server(authed) -> None:
    recorded: dict = {}

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):  # noqa: N802
            recorded["auth"] = self.headers.get("authorization", "")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(
                json.dumps({"id": "req_1", "model": "mimo-mock", "choices": [{"message": {"content": "pong"}}]}).encode()
            )

        def log_message(self, *args: object) -> None:
            return

    server = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    port = server.server_address[1]
    try:
        authed["post"](
            "/api/v1/e3/providers/config",
            {"provider_type": "openai-compatible", "profile_id": "xiaomi-mimo",
             "base_url": f"http://127.0.0.1:{port}", "model": "mimo-mock", "api_key": "sk-mocksecret"},
        )
        result = authed["post"]("/api/v1/e3/providers/openai-compatible/test", {}).json()
        assert result["success"] is True
        assert result["reported_model"] == "mimo-mock"
        assert "sk-mocksecret" not in json.dumps(result)
        assert recorded.get("auth") == "Bearer sk-mocksecret"
    finally:
        server.shutdown()


def test_provider_secret_redaction(authed) -> None:
    status = authed["post"](
        "/api/v1/e3/providers/config",
        {"provider_type": "openai-compatible", "profile_id": "custom-openai",
         "base_url": "https://example.invalid", "model": "m", "api_key": "sk-testsecret123456"},
    ).json()["provider"]
    body = json.dumps(status)
    assert "sk-testsecret123456" not in body
    assert "testsecret" not in body


# ---------------------------------------------------------------- decisions


def test_review_and_decision(authed, imported) -> None:
    profile_id = _make_profile(authed)
    task_id, run_id = _create_approve_run(authed, imported, profile_id)
    finished = _wait_run(authed["client"], run_id)
    decided = authed["post"](f"/api/v1/e3/runs/{run_id}/decide", {"decision": "APPROVED", "note": "ok"}).json()["run"]
    assert decided["status"] == "APPROVED"


def test_report_export_generic_schema(authed, imported) -> None:
    profile_id = _make_profile(authed)
    task_id, run_id = _create_approve_run(authed, imported, profile_id)
    finished = _wait_run(authed["client"], run_id)
    report = authed["get"](f"/api/v1/e3/runs/{run_id}/report?format=json").json()["report"]
    assert report["task_id"] == task_id
    assert report["host_type"] == "command"
    assert report["provider_type"] == "deterministic"
    assert report["model_request_count"] == finished["model_request_count"]
    assert "claude" not in json.dumps(report).lower() or report["host_type"] != "claude-code"


def test_run_persists_across_restart(tmp_path: Path) -> None:
    install = tmp_path / "install"
    harness = build_product_harness(install)
    demo = tmp_path / "demo"
    shutil.copytree(DEMO, demo)

    with TestClient(harness["app"]) as client:
        client.post("/api/v1/session/bootstrap", headers={"Origin": "http://testserver"}, json={})
        csrf = client.cookies.get("aes_csrf", "")
        h = {"x-csrf-token": csrf, "Origin": "http://testserver"}
        client.post("/api/v1/setup/run", json={}, headers=h)
        project = client.post("/api/v1/projects/import", json={"path": str(demo)}, headers=h).json()["project"]
        profile = client.post(
            "/api/v1/e3/execution-profiles",
            json={"name": "p", "host_type": "command", "provider_type": "deterministic"}, headers=h,
        ).json()["profile"]
        task = client.post(
            "/api/v1/e3/tasks", json={"project_id": project["project_id"], "title": "p", "goal": "g"}, headers=h
        ).json()["task"]
        plan = client.post(
            f"/api/v1/e3/tasks/{task['task_id']}/plan",
            json={"execution_profile_id": profile["profile_id"]}, headers=h,
        ).json()["plan"]
        client.post(f"/api/v1/e3/tasks/{task['task_id']}/plan/{plan['plan_id']}/approve", json={}, headers=h)
        run = client.post(
            f"/api/v1/e3/tasks/{task['task_id']}/run",
            json={"execution_profile_id": profile["profile_id"]}, headers=h,
        ).json()["run"]
        run_id = run["run_id"]
        _wait_run(client, run_id)
        time.sleep(1)
        client.post(f"/api/v1/e3/runs/{run_id}/decide", json={"decision": "APPROVED"}, headers=h)

    harness2 = build_product_harness(install)
    with TestClient(harness2["app"]) as client:
        client.post("/api/v1/session/bootstrap", headers={"Origin": "http://testserver"}, json={})
        run = client.get(f"/api/v1/e3/runs/{run_id}").json()["run"]
        assert run["status"] == "APPROVED"
        assert run["review"] is not None
        assert run["diff"]
