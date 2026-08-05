"""S13 Usability Repair: config center, demo audit, review actions, task scope,
natural-language project creation."""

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


def _setup(authed) -> None:
    authed["post"]("/api/v1/setup/run", {})


# ------------------------------------------------------------ config center


def test_config_center_catalog_grouped_and_chinese(authed) -> None:
    _setup(authed)
    catalog = authed["get"]("/api/v1/settings/catalog").json()
    keys = [g["key"] for g in catalog["groups"]]
    assert keys == ["agent_host", "model_provider", "execution_profile",
                    "security_permissions", "task_budget", "logs_diagnostics"]
    # Every item carries the productized Chinese metadata fields.
    all_items = [item for g in catalog["groups"] for item in g["items"]]
    assert all_items, "catalog must not be empty"
    for item in all_items:
        for field in ("key", "zh_name", "description", "purpose", "required",
                      "default", "example", "risk", "applies_when", "type"):
            assert field in item, f"missing {field} in {item['key']}"
        assert isinstance(item["zh_name"], str) and item["zh_name"], "zh_name required"
    # Presets and secret policy are present.
    assert catalog["presets"]
    assert "secret_policy" in catalog
    # No raw secret value is rendered.
    serialized = json.dumps(catalog, ensure_ascii=False)
    assert "Bearer " not in serialized


# ------------------------------------------------------------ demo experience


def test_demo_experience_runs_audit_and_is_reviewable(authed, harness) -> None:
    _setup(authed)
    result = authed["post"]("/api/v1/experience/demo-experience", {}).json()
    assert result["project"]["project_id"]
    assert result["audit"]["audit_id"]
    audit_id = result["audit"]["audit_id"]
    # The audit is genuinely runnable (path validation passes for workspace).
    audit = authed["get"]("/api/v1/audits/" + audit_id).json()["audit"]
    assert audit["project_id"] == result["project"]["project_id"]
    assert audit["score"]["overall_status"] in ("PASS", "REVIEW_REQUIRED", "MUST_FAIL")
    # The review is reachable.
    review = authed["get"]("/api/v1/audits/" + audit_id + "/review").json()["review"]
    assert review["audit_id"] == audit_id
    # Demo lives in the workspace (importable), not in the AES data dir.
    demo_root = harness["services"].dirs.workspace / "experience-demo"
    assert (demo_root / "src" / "aes_demo" / "client.py").exists()


def test_demo_project_is_idempotent(authed) -> None:
    _setup(authed)
    first = authed["post"]("/api/v1/experience/demo-project", {}).json()["project"]
    second = authed["post"]("/api/v1/experience/demo-project", {}).json()["project"]
    assert first["project_id"] == second["project_id"]
    projects = authed["get"]("/api/v1/projects").json()["projects"]
    assert len([p for p in projects if "experience-demo" in p["path"]]) == 1


# ------------------------------------------------------------ review actions


def test_review_guidance_and_fix_task(authed) -> None:
    _setup(authed)
    result = authed["post"]("/api/v1/experience/demo-experience", {}).json()
    audit_id = result["audit"]["audit_id"]

    guidance = authed["get"]("/api/v1/audits/" + audit_id + "/review-guidance").json()["guidance"]
    assert "approve" in guidance and "reject" in guidance
    assert guidance["never_automatic"]

    # A fix task with no approved findings is rejected with a hint.
    resp = authed["post"]("/api/v1/audits/" + audit_id + "/fix-task", {"finding_ids": []})
    assert resp.status_code in (400, 409)
    assert "没有可纳入修复任务" in resp.json()["error"]

    # Approve an actionable finding, then create the fix task.
    review = authed["get"]("/api/v1/audits/" + audit_id + "/review").json()["review"]
    actionable = [f for f in review["findings"] if f["requires_action"]]
    if actionable:
        target = actionable[0]
        authed["post"]("/api/v1/audits/" + audit_id + "/review",
                       {"finding_id": target["finding_id"], "decision": "APPROVED", "note": "同意"})
        fixed = authed["post"]("/api/v1/audits/" + audit_id + "/fix-task",
                               {"finding_ids": [target["finding_id"]]}).json()
        assert fixed["task"]["task_id"]
        assert target["finding_id"] in fixed["actionable"]
        # The fix task is created but NOT executed (no plan, no run).
        task = authed["get"]("/api/v1/e3/tasks/" + fixed["task"]["task_id"]).json()["task"]
        assert task["plan"] is None
        assert task["runs"] == []


# ------------------------------------------------------------ task scope


def test_task_create_with_file_scope(authed) -> None:
    _setup(authed)
    demo = authed["post"]("/api/v1/experience/demo-project", {}).json()["project"]
    task = authed["post"]("/api/v1/e3/tasks", {
        "project_id": demo["project_id"],
        "title": "范围限定任务",
        "goal": "只修改 client.py 并补测试",
        "files_allowed": ["src/aes_demo/client.py", "tests/test_client.py"],
        "test_command": "pytest tests -q",
    }).json()["task"]
    assert task["files_allowed"] == ["src/aes_demo/client.py", "tests/test_client.py"]
    assert task["test_command"] == "pytest tests -q"
    plan = authed["post"]("/api/v1/e3/tasks/" + task["task_id"] + "/plan", {}).json()["plan"]
    assert plan["files_allowed"] == task["files_allowed"]
    assert plan["test_command"] == task["test_command"]


# --------------------------------------------------- natural-language creation


def test_project_generate_deterministic_and_create(authed, harness) -> None:
    _setup(authed)
    # No provider configured -> deterministic template path.
    proposal = authed["post"]("/api/v1/projects/generate", {
        "prompt": "创建一个 Python FastAPI 项目，包含用户登录、JWT、PostgreSQL、Docker 和基础测试。",
    }).json()
    assert proposal["source"] == "template"
    arch = proposal["architecture"]
    for section in ("goal", "tech_stack", "modules", "directory_structure", "data_models",
                    "api_design", "security_plan", "testing_plan", "deployment_plan",
                    "implementation_steps", "risks", "open_questions"):
        assert section in arch
    assert "fastapi" in [t.lower() for t in arch["tech_stack"]]
    assert any("jwt" in t.lower() for t in arch["tech_stack"])

    # Nothing was written before approval.
    workspace = harness["services"].dirs.workspace
    assert not list(workspace.glob("*-fastapi-*"))

    # Approve -> create a CONTROLLED TASK in the workspace. AES writes only the
    # control metadata; a real Coding Agent creates the business code later.
    target = workspace / "fastapi-demo"
    created = authed["post"]("/api/v1/projects/create", {
        "prompt": "创建一个 Python FastAPI 项目",
        "architecture": arch,
        "target_path": str(target),
    }).json()
    assert created["project"]["project_id"]
    assert (target / ".aes" / "project.json").exists()
    assert not (target / "pyproject.toml").exists(), "AES must not write business code"
    assert not (target / "README.md").exists(), "AES must not write business code"
    # Imported into AES and a controlled task was created (not executed).
    task = authed["get"]("/api/v1/e3/tasks/" + created["task"]["task_id"]).json()["task"]
    assert task["project_id"] == created["project"]["project_id"]
    assert task["runs"] == []
    assert task["acceptance_criteria"]
    assert task["files_allowed"] == ["**"]


def test_project_create_refuses_aes_data_dir(authed, harness) -> None:
    _setup(authed)
    proposal = authed["post"]("/api/v1/projects/generate", {
        "prompt": "创建一个 Python 命令行工具",
    }).json()
    forbidden = harness["services"].dirs.data / "inside"
    resp = authed["post"]("/api/v1/projects/create", {
        "prompt": "创建一个 Python 命令行工具",
        "architecture": proposal["architecture"],
        "target_path": str(forbidden),
    })
    assert resp.status_code == 400
    assert "AES" in resp.json()["error"]
    assert not forbidden.exists()
