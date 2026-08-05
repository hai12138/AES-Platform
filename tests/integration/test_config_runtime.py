"""S13 Configuration Clarity and Runtime Repair: integration coverage.

Covers:
- model-service connections (multi-instance CRUD, default, enable/disable,
  delete-with-reference-check, persisted test result);
- execution profiles pinning a connection + the final effective-source preview;
- planning-model availability diagnosis (deterministic is never a planning LLM);
- packaged test executor resolution evidence (resolved command / python path /
  env source) and the distinct event-origin labels;
- Review bulk actions + idempotent approved-findings -> repair task.

All offline (Fixture/Command host + Deterministic / local mock), no paid calls.
"""

from __future__ import annotations

import shutil
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from aes_validator.model.enums import FindingStatus, Severity
from aes_validator.model.types import Finding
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
        return client.post(path, json=payload, headers={"x-csrf-token": csrf, "Origin": "http://testserver"})

    def get(path: str):
        return client.get(path)

    def delete(path: str):
        return client.delete(path, headers={"x-csrf-token": csrf, "Origin": "http://testserver"})

    return {"post": post, "get": get, "delete": delete, "client": client}


@pytest.fixture()
def imported(harness, authed, tmp_path: Path) -> str:
    authed["post"]("/api/v1/setup/run", {})
    demo = tmp_path / "demo"
    shutil.copytree(DEMO, demo)
    project = authed["post"]("/api/v1/projects/import", {"path": str(demo)}).json()["project"]
    return project["project_id"]


def _wait_run(client, run_id: str, timeout: int = 120) -> dict:
    deadline = time.time() + timeout
    while time.time() < deadline:
        run = client.get(f"/api/v1/e3/runs/{run_id}").json()["run"]
        if run["status"] in ("COMPLETED", "FAILED", "CANCELLED", "POLICY_VIOLATION",
                             "BUDGET_EXHAUSTED", "REVIEW_FAILED", "APPROVED", "REJECTED"):
            return run
        time.sleep(1)
    raise AssertionError("run did not finish in time")


def _make_openai_connection(authed, name: str, model: str, api_key: str = "test-key") -> str:
    conn = authed["post"](
        "/api/v1/e3/model-services",
        {
            "name": name,
            "provider_type": "openai-compatible",
            "profile_id": "custom-openai",
            "base_url": "https://offline.local/v1",
            "model": model,
            "api_key": api_key,
            "purpose": "any",
        },
    ).json()["connection"]
    return conn["connection_id"]


# ---------------------------------------------------------- model connections


def test_model_service_connection_multi_instance_crud(authed) -> None:
    c1 = _make_openai_connection(authed, "连接 A", "model-a")
    c2 = _make_openai_connection(authed, "连接 B", "model-b")
    # Two connections of the SAME provider type coexist.
    assert c1 != c2

    listed = authed["get"]("/api/v1/e3/model-services").json()["connections"]
    assert {c["name"] for c in listed} >= {"连接 A", "连接 B"}
    assert all(c["secret_ref"].startswith("session:") for c in listed)
    assert all(c["status"] == "CONFIGURED" for c in listed)

    # Update (rename + model), copy, set-default, enable/disable.
    patched = authed["client"].patch(
        f"/api/v1/e3/model-services/{c1}",
        json={"name": "连接 A 改", "model": "model-a2"},
        headers={"x-csrf-token": authed["client"].cookies.get("aes_csrf", ""), "Origin": "http://testserver"},
    ).json()["connection"]
    assert patched["name"] == "连接 A 改"
    assert patched["model"] == "model-a2"

    clone = authed["post"](f"/api/v1/e3/model-services/{c1}/copy", {}).json()["connection"]
    assert clone["name"] == "连接 A 改（副本）"
    assert clone["connection_id"] != c1

    defaulted = authed["post"](f"/api/v1/e3/model-services/{c1}/set-default", {}).json()["connection"]
    assert defaulted["is_default"] is True
    for row in authed["get"]("/api/v1/e3/model-services").json()["connections"]:
        assert row["is_default"] == (row["connection_id"] == c1)

    disabled = authed["post"](f"/api/v1/e3/model-services/{c2}/enabled", {"enabled": False}).json()["connection"]
    assert disabled["enabled"] is False

    removed = authed["delete"](f"/api/v1/e3/model-services/{c2}")
    assert removed.status_code == 200
    ids = {c["connection_id"] for c in authed["get"]("/api/v1/e3/model-services").json()["connections"]}
    assert c2 not in ids


def test_model_connection_delete_blocked_by_reference(authed) -> None:
    conn_id = _make_openai_connection(authed, "被引用的连接", "model-x")
    profile = authed["post"](
        "/api/v1/e3/execution-profiles",
        {"name": "XPR-引用", "host_type": "command", "provider_connection_id": conn_id},
    ).json()["profile"]
    refs = authed["get"](f"/api/v1/e3/model-services/{conn_id}/references").json()
    assert [p["profile_id"] for p in refs["execution_profiles"]] == [profile["profile_id"]]

    resp = authed["delete"](f"/api/v1/e3/model-services/{conn_id}")
    assert resp.status_code == 409
    assert "CONNECTION_REFERENCED" in resp.json().get("code", "")
    # The connection still exists.
    assert authed["get"](f"/api/v1/e3/model-services/{conn_id}").status_code == 200


def test_model_connection_test_persists_result(authed) -> None:
    conn = authed["post"](
        "/api/v1/e3/model-services",
        {
            "name": "离线确定性连接",
            "provider_type": "deterministic",
            "profile_id": "deterministic",
            "base_url": "offline://local",
            "model": "deterministic",
            "purpose": "any",
        },
    ).json()["connection"]
    result = authed["post"](f"/api/v1/e3/model-services/{conn['connection_id']}/test", {}).json()["result"]
    assert result["success"] is True
    # Persisted on the connection (持久显示测试结果).
    conn2 = authed["get"](f"/api/v1/e3/model-services/{conn['connection_id']}").json()["connection"]
    assert conn2["last_test_result"]["success"] is True
    assert conn2["last_test_result"]["reported_model"] == "deterministic"


# ------------------------------------------------------- execution profiles


def test_execution_profile_pins_connection_and_effective_source(authed) -> None:
    conn_id = _make_openai_connection(authed, "规划连接", "plan-model")
    profile = authed["post"](
        "/api/v1/e3/execution-profiles",
        {"name": "XPR-连接", "host_type": "command", "provider_connection_id": conn_id},
    ).json()["profile"]
    assert profile["provider_control_mode"] == "AES_MANAGED"
    assert profile["provider_connection_id"] == conn_id
    assert profile["provider_type"] == "openai-compatible"

    source = authed["get"](f"/api/v1/e3/execution-profiles/{profile['profile_id']}/effective-source").json()
    assert source["mode_label"] == "AES 指定模型服务"
    assert source["connection_name"] == "规划连接"
    assert source["model"] == "plan-model"
    assert source["secret_masked"]
    assert "provider_type" in source["applies_fields"]


def test_execution_profile_host_managed_mode(authed) -> None:
    profile = authed["post"](
        "/api/v1/e3/execution-profiles",
        {"name": "Host 管理", "host_type": "command"},
    ).json()["profile"]
    assert profile["provider_control_mode"] == "HOST_MANAGED"
    source = authed["get"](f"/api/v1/e3/execution-profiles/{profile['profile_id']}/effective-source").json()
    assert source["model_source"] == "Coding Agent 执行器管理"
    assert source["applies_fields"] == []


# ------------------------------------------------------- planning-model gating


def test_planning_model_status_deterministic_not_counted(authed) -> None:
    status = authed["get"]("/api/v1/e3/planning-model/status").json()
    assert status["available"] is False

    # Deterministic is offline/replay-only — NOT a usable planning LLM.
    authed["post"](
        "/api/v1/e3/model-services",
        {
            "name": "仅离线",
            "provider_type": "deterministic",
            "profile_id": "deterministic",
            "base_url": "offline://local",
            "model": "deterministic",
            "purpose": "planning",
        },
    )
    status = authed["get"]("/api/v1/e3/planning-model/status").json()
    assert status["available"] is False

    # A real openai-compatible planning connection makes it usable.
    _make_openai_connection(authed, "真实规划模型", "gpt-x", api_key="k")
    status = authed["get"]("/api/v1/e3/planning-model/status").json()
    assert status["available"] is True


def test_project_generate_degrades_with_reason(authed) -> None:
    proposal = authed["post"]("/api/v1/projects/generate", {"prompt": "创建一个 FastAPI 项目"}).json()
    assert proposal["source"] == "template"
    assert "AES 规划模型" in proposal["reason"]
    assert proposal.get("planning_diagnosis", {}).get("available") is False


# --------------------------------------------- packaged executor + event sources


def test_run_records_runtime_resolution_and_event_sources(authed, imported) -> None:
    profile = authed["post"](
        "/api/v1/e3/execution-profiles",
        {"name": "命令+离线", "host_type": "command", "provider_type": "deterministic", "model": "deterministic"},
    ).json()["profile"]

    task = authed["post"](
        "/api/v1/e3/tasks",
        {"project_id": imported, "title": "运行时解析", "goal": "修复示例项目的 HTTP 客户端，为其设置显式超时。"},
    ).json()["task"]
    plan = authed["post"](f"/api/v1/e3/tasks/{task['task_id']}/plan", {"execution_profile_id": profile["profile_id"]}).json()["plan"]
    authed["post"](f"/api/v1/e3/tasks/{task['task_id']}/plan/{plan['plan_id']}/approve", {})
    run = authed["post"](f"/api/v1/e3/tasks/{task['task_id']}/run", {"execution_profile_id": profile["profile_id"]}).json()["run"]
    finished = _wait_run(authed["client"], run["run_id"])

    # AES independent test execution records the interpreter resolution.
    assert finished["test_results"], "AES must persist the primary test result"
    primary = next((t for t in finished["test_results"] if t["kind"] == "primary"), finished["test_results"][0])
    assert primary["python_path"], "python_path must be recorded"
    assert primary["env_source"] in ("configured", "project-venv", "path-probe", "project-specified")
    assert primary["resolved_command"], "resolved_command must be recorded"
    assert primary["resolved_command"] != primary["command"]

    # Event origins are distinguishable — never the legacy "host" label.
    sources = {e["source"] for e in finished["events"]}
    assert "host" not in sources
    assert "aes-test-executor" in sources
    assert "aes" in sources


def test_events_carry_review_source(authed, imported) -> None:
    profile = authed["post"](
        "/api/v1/e3/execution-profiles",
        {"name": "命令+离线2", "host_type": "command", "provider_type": "deterministic", "model": "deterministic"},
    ).json()["profile"]
    task = authed["post"](
        "/api/v1/e3/tasks",
        {"project_id": imported, "title": "事件来源", "goal": "修复示例项目，为 HTTP 客户端设置显式超时。"},
    ).json()["task"]
    plan = authed["post"](f"/api/v1/e3/tasks/{task['task_id']}/plan", {"execution_profile_id": profile["profile_id"]}).json()["plan"]
    authed["post"](f"/api/v1/e3/tasks/{task['task_id']}/plan/{plan['plan_id']}/approve", {})
    run = authed["post"](f"/api/v1/e3/tasks/{task['task_id']}/run", {"execution_profile_id": profile["profile_id"]}).json()["run"]
    finished = _wait_run(authed["client"], run["run_id"])
    by_type = {e["event_type"]: e["source"] for e in finished["events"]}
    if "review_completed" in by_type:
        assert by_type["review_completed"] == "aes-reviewer"
    if "tests_completed" in by_type:
        assert by_type["tests_completed"] == "aes-test-executor"


# ----------------------------------------------------------- review bulk / fix-task


def _seed_audit(harness, project_id: str, audit_id: str = "AUDIT-CFG") -> str:
    validator = harness["services"].validator
    findings = [
        Finding(
            finding_id="CFG-F1", audit_id=audit_id, rule_id="SEC-001", rule_version="1",
            profile_ids=[], validator_id="v", validator_version="1",
            status=FindingStatus.REVIEW_REQUIRED, severity=Severity.HIGH, confidence=0.9,
            title="明文密钥", message="检测到硬编码密钥", file="src/app.py",
            start_line=1, end_line=2, start_column=None, end_column=None,
            evidence=[], evidence_hash="h1", risk="high", remediation="改用环境变量",
            exception="", related_findings=[], detected_at="2026-01-01T00:00:00",
        ),
        Finding(
            finding_id="CFG-F2", audit_id=audit_id, rule_id="SEC-002", rule_version="1",
            profile_ids=[], validator_id="v", validator_version="1",
            status=FindingStatus.REVIEW_REQUIRED, severity=Severity.MEDIUM, confidence=0.8,
            title="缺少超时", message="HTTP 客户端未设置显式超时", file="src/aes_demo/client.py",
            start_line=3, end_line=3, start_column=None, end_column=None,
            evidence=[], evidence_hash="h2", risk="medium", remediation="设置 timeout=",
            exception="", related_findings=[], detected_at="2026-01-01T00:00:00",
        ),
        Finding(
            finding_id="CFG-F3", audit_id=audit_id, rule_id="DOC-001", rule_version="1",
            profile_ids=[], validator_id="v", validator_version="1",
            status=FindingStatus.PASS, severity=Severity.LOW, confidence=1.0,
            title="文档齐全", message="", file="", start_line=None, end_line=None,
            start_column=None, end_column=None, evidence=[], evidence_hash="h3", risk="",
            remediation="", exception="", related_findings=[], detected_at="2026-01-01T00:00:00",
        ),
    ]
    validator.save_audit(
        {
            "audit_id": audit_id, "project_id": project_id,
            "standard_release": "r", "standard_snapshot": "s", "standard_fingerprint": "f",
            "profile_ids": [], "profile_versions": {}, "score": None,
        },
        applicability=[], findings=findings, validator_runs=[],
    )
    return audit_id


def test_review_batch_actions(authed, harness, imported) -> None:
    audit_id = _seed_audit(harness, imported)
    review = authed["get"](f"/api/v1/audits/{audit_id}/review").json()["review"]
    assert review["total_requires_action"] == 2
    assert review["pending_review"] == 2

    # Filtered bulk approve (severity HIGH -> CFG-F1 only).
    result = authed["post"](
        f"/api/v1/audits/{audit_id}/review/batch",
        {"decision": "APPROVED", "filter": {"severity": "HIGH"}},
    ).json()
    assert len(result["applied"]) == 1
    assert result["applied"][0]["finding_id"] == "CFG-F1"

    # Explicit bulk approve for the remaining actionable finding.
    result = authed["post"](
        f"/api/v1/audits/{audit_id}/review/batch",
        {"decision": "APPROVED", "finding_ids": ["CFG-F2"]},
    ).json()
    assert len(result["applied"]) == 1
    review = authed["get"](f"/api/v1/audits/{audit_id}/review").json()["review"]
    assert review["pending_review"] == 0

    # The PASS finding is never actioned.
    batch = authed["post"](
        f"/api/v1/audits/{audit_id}/review/batch",
        {"decision": "REJECTED"},
    ).json()
    assert all(a["finding_id"] != "CFG-F3" for a in batch["applied"])


def test_fix_task_draft_and_idempotent_create(authed, harness, imported) -> None:
    audit_id = _seed_audit(harness, imported)
    authed["post"](
        f"/api/v1/audits/{audit_id}/review/batch",
        {"decision": "APPROVED", "finding_ids": ["CFG-F1", "CFG-F2"]},
    )

    # Draft preview — nothing is written.
    draft = authed["post"](
        f"/api/v1/audits/{audit_id}/fix-task-draft",
        {"finding_ids": ["CFG-F1", "CFG-F2"]},
    ).json()
    assert draft["finding_ids"] == ["CFG-F1", "CFG-F2"]
    assert "src/app.py" in draft["files_allowed"]
    assert draft["acceptance_criteria"]
    assert draft["already_linked"] == []

    # Create the task: both findings become linked.
    created = authed["post"](
        f"/api/v1/audits/{audit_id}/fix-task",
        {"finding_ids": ["CFG-F1", "CFG-F2"]},
    ).json()
    assert created["task"]["task_id"]
    assert set(created["linked"]) == {"CFG-F1", "CFG-F2"}

    review = authed["get"](f"/api/v1/audits/{audit_id}/review").json()["review"]
    by_id = {f["finding_id"]: f for f in review["findings"]}
    assert by_id["CFG-F1"]["task_id"] == created["task"]["task_id"]

    # Idempotency: a second create must NOT spawn a new task.
    again = authed["post"](
        f"/api/v1/audits/{audit_id}/fix-task",
        {"finding_ids": ["CFG-F1", "CFG-F2"]},
    ).json()
    assert again.get("idempotent") is True
    assert again["task"]["task_id"] == created["task"]["task_id"]
