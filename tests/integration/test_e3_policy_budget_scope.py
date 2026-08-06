"""S13 E3: Policy Engine, file-scope enforcement, model budget and cancel.

The PolicyEngine is host-independent (spec 14). Even a host that has no native
file allowlist must be stopped by AES when it writes out of scope or exceeds
the model request budget (compensating control). The live-handle cancel bug is
covered here: the monitor must cancel the running handle, not a prepared
request.
"""

from __future__ import annotations

import shutil
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from aes_api.e3.contracts import HostExecutionEvent, HostExecutionResult
from aes_api.e3.hosts import FixtureAgentHost
from aes_api.e3.policy import ExecutionPolicy, PolicyEngine
from tests.fixtures.product_helpers import build_product_harness

REPO_ROOT = Path(__file__).resolve().parents[2]
DEMO = REPO_ROOT / "examples" / "aes-demo-project"


# ------------------------------------------------------------ policy engine


def test_policy_validate_plan_rejects_oversized_budget_and_empty_scope() -> None:
    engine = PolicyEngine()
    # Unified budget rule (S13 §2): max is 100 (was 20). 101 must be rejected;
    # 100 is the legitimate ceiling.
    issues = engine.validate_plan(
        ExecutionPolicy(allowed_files=["src/aes_demo/client.py"], model_request_budget=101)
    )
    assert any("预算" in i for i in issues)
    ok = engine.validate_plan(
        ExecutionPolicy(allowed_files=["src/aes_demo/client.py"], model_request_budget=100)
    )
    assert not any("预算" in i for i in ok)
    issues = engine.validate_plan(ExecutionPolicy(allowed_files=[], model_request_budget=10))
    assert any("允许修改的文件" in i for i in issues)


def test_policy_validate_command_blocks_commit_push_global_config() -> None:
    engine = PolicyEngine()
    policy = ExecutionPolicy()
    assert engine.validate_command("git commit -m x", policy) == "git commit"
    assert engine.validate_command("git push origin main", policy) == "git push"
    assert engine.validate_command("echo hi", policy) is None
    assert engine.validate_command("code --global settings", policy) is not None
    allowed = ExecutionPolicy(allow_git_commit=True, allow_git_push=True)
    assert engine.validate_command("git commit -m x", allowed) is None


def test_policy_check_file_scope() -> None:
    engine = PolicyEngine()
    policy = ExecutionPolicy(
        allowed_files=["src/aes_demo/client.py"],
        forbidden_files=["pyproject.toml"],
    )
    assert engine.check_file_scope("src/aes_demo/client.py", policy) is None
    assert engine.check_file_scope("pyproject.toml", policy) == "FILE_FORBIDDEN_CHANGED"
    assert engine.check_file_scope("README.md", policy) == "FILE_OUT_OF_SCOPE"


# ------------------------------------------------------- scripted fixture


class _ScriptedFixtureAgentHost(FixtureAgentHost):
    """Fixture host whose events run on a timer so the monitor can act on them."""

    host_type = "scripted-fixture"

    def __init__(self, events: list[dict], delay: float = 0.3) -> None:
        super().__init__(fixture_events=events)
        self.delay = delay

    def start(self, execution, event_sink):
        return _ScriptedHandle(self, execution, event_sink)

    def cancel(self, handle):
        if isinstance(handle, _ScriptedHandle):
            handle.cancelled = True
        return {"cancelled": True}

    def collect_result(self, handle):
        return handle.collect()


class _ScriptedHandle:
    def __init__(self, host: _ScriptedFixtureAgentHost, execution, sink) -> None:
        self.host = host
        self.execution = execution
        self.sink = sink
        self.cancelled = False
        self._result: HostExecutionResult | None = None
        import threading

        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def _run(self) -> None:
        request = self.execution.request
        sink = self.sink
        count = 0
        for step in self.host.fixture_events:
            if self.cancelled:
                sink.emit(HostExecutionEvent("cancelled", "HOST", status="cancelled", message="已取消"))
                self._result = HostExecutionResult(status="CANCELLED")
                return
            if step.get("type") == "assistant":
                count += 1
                sink.emit(
                    HostExecutionEvent(
                        "model_request", "MODEL", status="ok",
                        message=f"模型请求 #{count}", metadata={"count": count},
                    )
                )
            for change in step.get("changes", []):
                path = Path(request.working_directory) / change["path"]
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(change["content"], encoding="utf-8")
            time.sleep(self.host.delay)
        sink.emit(HostExecutionEvent("host_finished", "HOST", status="ok", message="执行完成"))
        self._result = HostExecutionResult(status="COMPLETED", model_request_count=count, reported_model="scripted")

    def collect(self) -> HostExecutionResult:
        self._thread.join(timeout=120)
        return self._result or HostExecutionResult(status="FAILED", message="scripted did not finish")

    def is_alive(self) -> bool:
        return self._thread.is_alive()


def _bad_scope_events() -> list[dict]:
    return [
        {"type": "assistant", "model": "scripted", "message": "分析中"},
        {"type": "edit", "changes": [{"path": "pyproject.toml", "content": 'name = "tampered"\n'}]},
        {"type": "assistant", "model": "scripted", "message": "完成"},
    ]


def _many_assistant_events(n: int = 30) -> list[dict]:
    return [{"type": "assistant", "model": "scripted", "message": f"step {i}"} for i in range(n)]


# --------------------------------------------------------------- fixtures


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

    return {"post": post, "get": get, "client": client}


def _import_demo(authed, tmp_path: Path, harness) -> str:
    authed["post"]("/api/v1/setup/run", {})
    demo = tmp_path / "demo"
    shutil.copytree(DEMO, demo)
    project = authed["post"]("/api/v1/projects/import", {"path": str(demo)}).json()["project"]
    return project["project_id"]


def _make_profile(authed, host_type: str, max_requests: int = 20) -> str:
    profile = authed["post"](
        "/api/v1/e3/execution-profiles",
        {"name": f"{host_type}-p", "host_type": host_type, "max_model_requests": max_requests},
    ).json()["profile"]
    return profile["profile_id"]


def _create_approve(authed, project_id: str, profile_id: str) -> str:
    task = authed["post"](
        "/api/v1/e3/tasks",
        {"project_id": project_id, "title": "policy test", "goal": "add timeouts and tests"},
    ).json()["task"]
    plan = authed["post"](f"/api/v1/e3/tasks/{task['task_id']}/plan", {"execution_profile_id": profile_id}).json()["plan"]
    authed["post"](f"/api/v1/e3/tasks/{task['task_id']}/plan/{plan['plan_id']}/approve", {})
    run = authed["post"](f"/api/v1/e3/tasks/{task['task_id']}/run", {"execution_profile_id": profile_id}).json()["run"]
    return run["run_id"]


def _wait_run(client, run_id: str, timeout: int = 120) -> dict:
    deadline = time.time() + timeout
    while time.time() < deadline:
        run = client.get(f"/api/v1/e3/runs/{run_id}").json()["run"]
        if run["status"] in ("COMPLETED", "FAILED", "CANCELLED", "POLICY_VIOLATION",
                             "BUDGET_EXHAUSTED", "REVIEW_FAILED", "APPROVED", "REJECTED"):
            return run
        time.sleep(0.5)
    raise AssertionError("run did not finish in time")


# --------------------------------------------------------------- behavior


def test_file_scope_violation_stops_run(authed, harness, tmp_path: Path) -> None:
    project_id = _import_demo(authed, tmp_path, harness)
    host = _ScriptedFixtureAgentHost(_bad_scope_events(), delay=0.4)
    harness["services"].e3.hosts.register(host)
    profile_id = _make_profile(authed, "scripted-fixture")
    run_id = _create_approve(authed, project_id, profile_id)
    finished = _wait_run(authed["client"], run_id)
    assert finished["status"] == "POLICY_VIOLATION"
    assert finished["policy_violation"]["type"] in ("FILE_FORBIDDEN_CHANGED", "FILE_OUT_OF_SCOPE")
    assert finished["policy_violation"]["path"] == "pyproject.toml"
    assert "POLICY" in {e["category"] for e in finished["events"]}


def test_model_budget_enforced_and_host_stopped(authed, harness, tmp_path: Path) -> None:
    project_id = _import_demo(authed, tmp_path, harness)
    host = _ScriptedFixtureAgentHost(_many_assistant_events(40), delay=0.3)
    harness["services"].e3.hosts.register(host)
    profile_id = _make_profile(authed, "scripted-fixture", max_requests=5)
    run_id = _create_approve(authed, project_id, profile_id)
    finished = _wait_run(authed["client"], run_id)
    # Budget exhaustion is its own governance status (not a generic violation).
    assert finished["status"] == "BUDGET_EXHAUSTED"
    assert finished["policy_violation"]["type"] == "MODEL_BUDGET_REACHED"
    # The host was actually stopped at the budget, not run to completion.
    assert finished["model_request_count"] <= 5
    assert finished["model_request_count"] >= 1


def test_cancel_stops_run(authed, harness, tmp_path: Path) -> None:
    project_id = _import_demo(authed, tmp_path, harness)
    host = _ScriptedFixtureAgentHost(_many_assistant_events(40), delay=0.5)
    harness["services"].e3.hosts.register(host)
    profile_id = _make_profile(authed, "scripted-fixture")
    run_id = _create_approve(authed, project_id, profile_id)
    time.sleep(0.9)  # let the run start and the host begin emitting
    authed["post"](f"/api/v1/e3/runs/{run_id}/cancel", {})
    finished = _wait_run(authed["client"], run_id)
    assert finished["status"] == "CANCELLED"
    assert finished["model_request_count"] < 40
