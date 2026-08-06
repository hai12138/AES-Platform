"""S13 Execution Control and Observability Repair: integration coverage.

Covers:
- execution-profile editing + versioning (v1 -> v2) + copy/enable/delete
- unified budget rules (max 100) + budget-100 execution
- profile snapshot frozen at run start (edits never change running/historical
  tasks)
- Preflight: invalid/disabled config blocks start BEFORE a RUNNING run exists
- task lifecycle: void / archive / clone + cancel records reason
- Finding unlock: a voided fix task releases the Finding for a new attempt
- onboarding provider state recomputed from real connections

All offline (Fixture/Command host + Deterministic / local mock).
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

    def patch(path: str, payload: dict):
        return client.patch(path, json=payload, headers={"x-csrf-token": csrf, "Origin": "http://testserver"})

    def delete(path: str):
        return client.delete(path, headers={"x-csrf-token": csrf, "Origin": "http://testserver"})

    return {"post": post, "get": get, "patch": patch, "delete": delete, "client": client}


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
                             "BUDGET_EXHAUSTED", "REVIEW_FAILED", "APPROVED", "REJECTED",
                             "VOIDED"):
            return run
        time.sleep(1)
    raise AssertionError("run did not finish in time")


def _create_approve_run(authed, project_id: str, profile_id: str) -> tuple[str, str]:
    task = authed["post"](
        "/api/v1/e3/tasks",
        {"project_id": project_id, "title": "执行控制任务", "goal": "修复示例项目，为 HTTP 客户端设置显式超时。"},
    ).json()["task"]
    plan = authed["post"](f"/api/v1/e3/tasks/{task['task_id']}/plan", {"execution_profile_id": profile_id}).json()["plan"]
    authed["post"](f"/api/v1/e3/tasks/{task['task_id']}/plan/{plan['plan_id']}/approve", {})
    run = authed["post"](f"/api/v1/e3/tasks/{task['task_id']}/run", {"execution_profile_id": profile_id}).json()["run"]
    return task["task_id"], run["run_id"]


# ------------------------------------------------ profile editing + versioning


def test_profile_edit_version_copy_enable_and_budget_100(authed) -> None:
    rules = authed["get"]("/api/v1/e3/budget-rules").json()
    assert rules["max_model_requests"] == 100

    created = authed["post"](
        "/api/v1/e3/execution-profiles",
        {"name": "预算100方案", "host_type": "command", "provider_type": "deterministic",
         "model": "deterministic", "max_model_requests": 100},
    ).json()["profile"]
    assert created["max_model_requests"] == 100
    assert created["version"] == 1
    assert created["enabled"] is True

    # Edit -> version bumps to 2.
    edited = authed["patch"](f"/api/v1/e3/execution-profiles/{created['profile_id']}", {"name": "预算100方案改"}).json()["profile"]
    assert edited["version"] == 2
    assert edited["name"] == "预算100方案改"

    # Copy -> fresh v1.
    clone = authed["post"](f"/api/v1/e3/execution-profiles/{created['profile_id']}/copy", {}).json()["profile"]
    assert clone["profile_id"] != created["profile_id"]
    assert clone["version"] == 1
    assert clone["name"].endswith("（副本）")

    # Enable/disable.
    disabled = authed["post"](f"/api/v1/e3/execution-profiles/{created['profile_id']}/enabled", {"enabled": False}).json()["profile"]
    assert disabled["enabled"] is False
    reenabled = authed["post"](f"/api/v1/e3/execution-profiles/{created['profile_id']}/enabled", {"enabled": True}).json()["profile"]
    assert reenabled["enabled"] is True

    # Budget above the unified max is rejected at save time.
    resp = authed["post"](
        "/api/v1/e3/execution-profiles",
        {"name": "非法预算", "host_type": "command", "provider_type": "deterministic", "max_model_requests": 101},
    )
    assert resp.status_code == 400
    assert "PROFILE_BUDGET_INVALID" in resp.json().get("code", "")


def test_profile_snapshot_frozen_at_run_start(authed, imported) -> None:
    profile = authed["post"](
        "/api/v1/e3/execution-profiles",
        {"name": "快照方案", "host_type": "command", "provider_type": "deterministic",
         "model": "deterministic", "max_model_requests": 30},
    ).json()["profile"]
    task_id, run_id = _create_approve_run(authed, imported, profile["profile_id"])
    _wait_run(authed["client"], run_id)

    # Editing the profile AFTER the run froze its snapshot must not change the
    # run's budget — new tasks use the new version.
    authed["patch"](f"/api/v1/e3/execution-profiles/{profile['profile_id']}", {"max_model_requests": 90})
    run = authed["get"](f"/api/v1/e3/runs/{run_id}").json()["run"]
    snapshot = run["profile_snapshot"]
    assert snapshot["max_model_requests"] == 30, "run snapshot must stay frozen"
    assert snapshot["profile_id"] == profile["profile_id"]
    assert snapshot.get("_frozen_at")

    # The profile now reports the new version.
    updated = authed["get"](f"/api/v1/e3/execution-profiles/{profile['profile_id']}").json()["profile"]
    assert updated["max_model_requests"] == 90
    assert updated["version"] >= 2


def test_preflight_blocks_before_run_exists(authed, imported) -> None:
    profile = authed["post"](
        "/api/v1/e3/execution-profiles",
        {"name": "将禁用方案", "host_type": "command", "provider_type": "deterministic",
         "model": "deterministic", "max_model_requests": 20},
    ).json()["profile"]
    task = authed["post"](
        "/api/v1/e3/tasks",
        {"project_id": imported, "title": "预检任务", "goal": "修复示例项目。"},
    ).json()["task"]
    plan = authed["post"](f"/api/v1/e3/tasks/{task['task_id']}/plan", {"execution_profile_id": profile["profile_id"]}).json()["plan"]
    authed["post"](f"/api/v1/e3/tasks/{task['task_id']}/plan/{plan['plan_id']}/approve", {})

    # Disable the profile -> preflight must fail BEFORE a RUNNING run is created.
    authed["post"](f"/api/v1/e3/execution-profiles/{profile['profile_id']}/enabled", {"enabled": False})
    resp = authed["post"](f"/api/v1/e3/tasks/{task['task_id']}/run", {"execution_profile_id": profile["profile_id"]})
    assert resp.status_code == 409
    body = resp.json()
    assert body.get("code") == "PREFLIGHT_FAILED"
    assert "执行方案" in body.get("error", "")

    # No run was created and the task is in the terminal FAILED_CONFIGURATION state.
    task_after = authed["get"](f"/api/v1/e3/tasks/{task['task_id']}").json()["task"]
    assert task_after["status"] in ("FAILED_CONFIGURATION", "FAILED_PRECHECK")
    assert len(task_after["runs"]) == 0

    # Re-enable -> can start normally.
    authed["post"](f"/api/v1/e3/execution-profiles/{profile['profile_id']}/enabled", {"enabled": True})
    resp = authed["post"](f"/api/v1/e3/tasks/{task['task_id']}/run", {"execution_profile_id": profile["profile_id"]})
    assert resp.status_code == 200
    _wait_run(authed["client"], resp.json()["run"]["run_id"])


# ------------------------------------------------------------- task lifecycle


def test_task_void_archive_clone(authed, imported) -> None:
    profile = authed["post"](
        "/api/v1/e3/execution-profiles",
        {"name": "生命周期方案", "host_type": "command", "provider_type": "deterministic", "model": "deterministic"},
    ).json()["profile"]
    task = authed["post"](
        "/api/v1/e3/tasks",
        {"project_id": imported, "title": "生命周期任务", "goal": "修复示例项目。"},
    ).json()["task"]
    plan = authed["post"](f"/api/v1/e3/tasks/{task['task_id']}/plan", {"execution_profile_id": profile["profile_id"]}).json()["plan"]
    authed["post"](f"/api/v1/e3/tasks/{task['task_id']}/plan/{plan['plan_id']}/approve", {})
    run = authed["post"](f"/api/v1/e3/tasks/{task['task_id']}/run", {"execution_profile_id": profile["profile_id"]}).json()["run"]

    # Cancel a RUNNING run: record reason/actor and reach a terminal CANCELLED.
    authed["post"](f"/api/v1/e3/runs/{run['run_id']}/cancel", {"reason": "验收取消"})
    cancelled = _wait_run(authed["client"], run["run_id"])
    assert cancelled["status"] == "CANCELLED"
    assert cancelled["cancelled_reason"] == "验收取消"

    # Void the task -> terminal VOIDED, releases findings.
    voided = authed["post"](f"/api/v1/e3/tasks/{task['task_id']}/void", {"reason": "验收作废"}).json()["task"]
    assert voided["status"] == "VOIDED"
    assert voided["voided"] is True
    assert voided["void_reason"] == "验收作废"

    # Clone -> new task with parent_task_id, old snapshot preserved.
    clone = authed["post"](f"/api/v1/e3/tasks/{task['task_id']}/clone", {}).json()["task"]
    assert clone["task_id"] != task["task_id"]
    assert clone["parent_task_id"] == task["task_id"]
    assert clone["status"] == "DRAFT"

    # Archive.
    archived = authed["post"](f"/api/v1/e3/tasks/{clone['task_id']}/archive", {}).json()["task"]
    assert archived["archived"] is True


# ----------------------------------------------------- finding unlock + attempts


def _seed_audit(harness, project_id: str, audit_id: str = "AUDIT-EXC") -> str:
    validator = harness["services"].validator
    validator.save_audit(
        {
            "audit_id": audit_id, "project_id": project_id,
            "standard_release": "r", "standard_snapshot": "s", "standard_fingerprint": "f",
            "profile_ids": [], "profile_versions": {}, "score": None,
        },
        applicability=[],
        findings=[
            Finding(
                finding_id="EXC-F1", audit_id=audit_id, rule_id="SEC-001", rule_version="1",
                profile_ids=[], validator_id="v", validator_version="1",
                status=FindingStatus.REVIEW_REQUIRED, severity=Severity.HIGH, confidence=0.9,
                title="明文密钥", message="检测到硬编码密钥", file="src/app.py",
                start_line=1, end_line=2, start_column=None, end_column=None,
                evidence=[], evidence_hash="h", risk="high", remediation="改用环境变量",
                exception="", related_findings=[], detected_at="2026-01-01T00:00:00",
            ),
        ],
        validator_runs=[],
    )
    return audit_id


def test_finding_unlock_after_void_keeps_attempt_history(authed, harness, imported) -> None:
    audit_id = _seed_audit(harness, imported)
    authed["post"](
        f"/api/v1/audits/{audit_id}/review/batch",
        {"decision": "APPROVED", "finding_ids": ["EXC-F1"]},
    )
    first = authed["post"](f"/api/v1/audits/{audit_id}/fix-task", {"finding_ids": ["EXC-F1"]}).json()
    first_task = first["task"]["task_id"]
    assert first["linked"]["EXC-F1"]["attempt_no"] == 1

    # An ACTIVE (DRAFT) task keeps the association — no duplicate.
    again = authed["post"](f"/api/v1/audits/{audit_id}/fix-task", {"finding_ids": ["EXC-F1"]}).json()
    assert again.get("idempotent") is True
    assert again["task"]["task_id"] == first_task

    # Void the fix task -> the Finding is released for a new attempt.
    authed["post"](f"/api/v1/e3/tasks/{first_task}/void", {"reason": "任务失败作废"})
    second = authed["post"](f"/api/v1/audits/{audit_id}/fix-task", {"finding_ids": ["EXC-F1"]}).json()
    second_task = second["task"]["task_id"]
    assert second_task != first_task
    assert second["linked"]["EXC-F1"]["attempt_no"] == 2
    assert sorted(second.get("released_from") or []) == [first_task]

    # Full history is preserved on the review.
    review = authed["get"](f"/api/v1/audits/{audit_id}/review").json()["review"]
    f1 = next(f for f in review["findings"] if f["finding_id"] == "EXC-F1")
    attempts = f1["attempts"]
    assert [a["attempt_no"] for a in attempts] == [1, 2]
    assert attempts[0]["task_id"] == first_task
    assert attempts[1]["task_id"] == second_task
    assert f1["task_id"] == second_task


# ----------------------------------------------------- onboarding provider state


def test_onboarding_provider_step_recomputed(authed) -> None:
    onboarding = authed["get"]("/api/v1/experience/onboarding").json()["onboarding"]
    provider = next(s for s in onboarding["steps"] if s["key"] == "provider")
    assert provider["done"] is False
    assert "尚未创建可用的真实模型连接" in provider.get("detail", "")

    # A real enabled planning connection that is explicitly allowed untested
    # completes the provider step immediately (recomputed live).
    authed["post"](
        "/api/v1/e3/model-services",
        {
            "name": "引导连接", "provider_type": "openai-compatible", "profile_id": "custom-openai",
            "base_url": "https://offline.local/v1", "model": "m", "api_key": "k",
            "purpose": "planning", "allow_untested": True,
        },
    )
    onboarding = authed["get"]("/api/v1/experience/onboarding").json()["onboarding"]
    provider = next(s for s in onboarding["steps"] if s["key"] == "provider")
    assert provider["done"] is True

    # Disabling it reverts the step.
    conn_id = authed["get"]("/api/v1/e3/model-services").json()["connections"][0]["connection_id"]
    authed["post"](f"/api/v1/e3/model-services/{conn_id}/enabled", {"enabled": False})
    onboarding = authed["get"]("/api/v1/experience/onboarding").json()["onboarding"]
    provider = next(s for s in onboarding["steps"] if s["key"] == "provider")
    assert provider["done"] is False
