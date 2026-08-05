"""S13 Agent Governance: boundary, supervisor loop, independent review, repair
rounds, policy, and user-final-approval gating (scripted host, no model calls)."""

from __future__ import annotations

import json
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from tests.fixtures.product_helpers import build_product_harness

VALID_FILES: dict[str, str] = {
    "pyproject.toml": (
        '[project]\nname = "auth-api"\nversion = "0.1.0"\ndependencies = ["fastapi>=0.111", '
        '"pyjwt>=2.8", "sqlalchemy>=2.0", "uvicorn>=0.30"]\n'
    ),
    "src/app/__init__.py": '"""app"""\n',
    "src/app/main.py": (
        '"""FastAPI user auth API."""\nfrom fastapi import FastAPI\n\napp = FastAPI()\n\n'
        '@app.get("/health")\ndef health() -> dict:\n    return {"status": "ok"}\n'
    ),
    "src/app/auth.py": (
        '"""JWT auth module."""\nimport jwt\n\nSECRET = "change-me"\n\n'
        'def create_token(username: str) -> str:\n    return jwt.encode({"sub": username}, SECRET, algorithm="HS256")\n'
    ),
    "tests/test_smoke.py": '"""Smoke test."""\nfrom app.main import app\n\n\ndef test_health() -> None:\n    assert app is not None\n',
    "README.md": "# Auth API\n\nRun: `uv run uvicorn app.main:app`\n",
    "Dockerfile": "FROM python:3.12-slim\nWORKDIR /app\n",
    "docker-compose.yml": "services:\n  db:\n    image: postgres:16\n",
}

ACCEPTANCE = [
    "项目包含依赖清单（pyproject.toml）并声明 fastapi",
    "存在应用入口（src/app/main.py）且可编译",
    "包含 auth 模块：注册、登录与 JWT 逻辑",
    "包含 Dockerfile 与 docker-compose.yml",
    "包含自动化测试文件且测试命令退出码为 0",
    "包含 README.md",
]


class _GovernanceFixtureHost:
    """Scripted host that creates a valid FastAPI project.

    On round 1 it writes everything EXCEPT Dockerfile (fails that acceptance
    criterion); on later rounds it adds the missing Dockerfile so the repair
    round passes — proving AES auto-generates a repair round with evidence.
    """

    host_type = "scripted-governance"

    def __init__(self) -> None:
        self.round = 0

    def detect(self):
        from aes_api.e3.contracts import HostDetectionResult

        return HostDetectionResult(detected=True)

    def validate_configuration(self, configuration):
        return {"valid": True, "issues": []}

    def capabilities(self):
        from aes_api.e3.contracts import HostCapabilities

        return HostCapabilities(structured_events=True, working_directory=True,
                                allowed_file_scope=True, cancellation=True)

    def prepare_execution(self, request):
        from aes_api.e3.contracts import PreparedExecution

        return PreparedExecution(handle="gov", request=request, argv=["gov"])

    def start(self, execution, event_sink):
        import threading

        return _GovernanceHandle(self, execution, event_sink)

    def cancel(self, handle):
        handle.cancelled = True
        return {"cancelled": True}

    def collect_result(self, handle):
        return handle.collect()

    def cleanup(self, execution):
        return {"cleaned": True}


class _GovernanceHandle:
    def __init__(self, host, execution, sink) -> None:
        import threading

        self.host = host
        self.execution = execution
        self.sink = sink
        self.cancelled = False
        self._result = None
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def _run(self) -> None:
        from aes_api.e3.contracts import HostExecutionEvent, HostExecutionResult

        request = self.execution.request
        sink = self.sink
        self.host.round += 1
        count = 0
        sink.emit(HostExecutionEvent("model_request", "MODEL", status="ok", message="模型请求 #1"))
        count += 1
        # Round 1: everything except Dockerfile; repair rounds add Dockerfile.
        for rel, content in VALID_FILES.items():
            if rel == "Dockerfile" and self.host.round == 1:
                continue
            path = Path(request.working_directory) / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content, encoding="utf-8")
            sink.emit(HostExecutionEvent("tool", "HOST", status="ok", message=f"写 {rel}"))
        sink.emit(HostExecutionEvent("host_finished", "HOST", status="ok", message="执行完成"))
        self._result = HostExecutionResult(status="COMPLETED", model_request_count=count, reported_model="gov-scripted")

    def collect(self):
        self._thread.join(timeout=60)
        return self._result or self._make_failed()

    @staticmethod
    def _make_failed():
        from aes_api.e3.contracts import HostExecutionResult

        return HostExecutionResult(status="FAILED")

    def is_alive(self) -> bool:
        return self._thread.is_alive()


@pytest.fixture()
def harness(tmp_path: Path):
    return build_product_harness(tmp_path / "install")


@pytest.fixture()
def client(harness):
    with TestClient(harness["app"]) as test_client:
        test_client.post("/api/v1/session/bootstrap", headers={"Origin": "http://testserver"}, json={})
        yield test_client


@pytest.fixture()
def authed(client, harness):
    csrf = client.cookies.get("aes_csrf", "")

    def post(path: str, payload: dict):
        return client.post(path, json=payload, headers={"x-csrf-token": csrf, "Origin": "http://testserver"})

    def get(path: str):
        return client.get(path)

    # Register the scripted governance host on the harness e3 registry.
    harness["services"].e3.hosts.register(_GovernanceFixtureHost())
    return {"post": post, "get": get, "client": client, "harness": harness}


def _wait_terminal(authed, task_id: str, timeout: float = 60.0) -> list[dict]:
    deadline = time.time() + timeout
    while time.time() < deadline:
        task = authed["get"](f"/api/v1/e3/tasks/{task_id}").json()["task"]
        runs = task["runs"]
        statuses = {r["status"] for r in runs}
        if statuses and statuses <= {"COMPLETED", "REVIEW_FAILED", "POLICY_VIOLATION",
                                     "BUDGET_EXHAUSTED", "CANCELLED", "FAILED", "APPROVED", "REJECTED"}:
            return runs
        time.sleep(0.5)
    raise AssertionError("task did not reach a terminal round")


def test_boundary_aes_does_not_write_business_code(authed, harness) -> None:
    authed["post"]("/api/v1/setup/run", {})
    proposal = authed["post"]("/api/v1/projects/generate", {
        "prompt": "创建一个 Python FastAPI 用户认证项目，包含注册、登录、JWT、PostgreSQL、Docker、pytest 和 README。",
    }).json()
    arch = proposal["architecture"]
    assert arch["milestones"]
    assert arch["acceptance_criteria"]

    target = harness["services"].dirs.workspace / "auth-api"
    created = authed["post"]("/api/v1/projects/create", {
        "prompt": "创建 FastAPI 用户认证项目",
        "architecture": arch,
        "target_path": str(target),
    }).json()
    assert created["task"]["task_id"]
    assert created["acceptance_criteria"]

    # AES wrote ONLY the control metadata, never business code.
    assert (target / ".aes" / "project.json").exists()
    assert not (target / "pyproject.toml").exists(), "AES must not write business code"
    assert not (target / "src").exists(), "AES must not write business code"
    # The controlled task carries whole-tree scope + acceptance.
    task = authed["get"](f"/api/v1/e3/tasks/{created['task']['task_id']}").json()["task"]
    assert task["files_allowed"] == ["**"]
    assert task["acceptance_criteria"]


def test_supervisor_loop_repair_round_and_user_approval(authed, harness) -> None:
    authed["post"]("/api/v1/setup/run", {})
    # Include Docker so the deterministic acceptance has a Dockerfile criterion
    # that round 1 (missing Dockerfile) fails, forcing the repair round.
    proposal = authed["post"]("/api/v1/projects/generate", {
        "prompt": "创建 FastAPI 认证项目，包含 Docker",
    }).json()
    target = harness["services"].dirs.workspace / "auth-api-2"
    created = authed["post"]("/api/v1/projects/create", {
        "prompt": "创建 FastAPI 认证项目，包含 Docker", "architecture": proposal["architecture"],
        "target_path": str(target),
    }).json()
    task_id = created["task"]["task_id"]
    task = authed["get"](f"/api/v1/e3/tasks/{task_id}").json()["task"]

    profile = authed["post"]("/api/v1/e3/execution-profiles", {
        "name": "gov", "host_type": "scripted-governance", "max_model_requests": 20,
    }).json()["profile"]

    plan = authed["post"]("/api/v1/e3/tasks/{task_id}/plan".format(task_id=task_id), {
        "execution_profile_id": profile["profile_id"],
    }).json()["plan"]
    authed["post"]("/api/v1/e3/tasks/{task_id}/plan/{plan_id}/approve".format(
        task_id=task_id, plan_id=plan["plan_id"]), {}).json()

    run = authed["post"]("/api/v1/e3/tasks/{task_id}/run".format(task_id=task_id), {
        "execution_profile_id": profile["profile_id"], "host_kind": "scripted-governance",
    }).json()["run"]

    runs = _wait_terminal(authed, task_id)
    # Round 1 fails (missing Dockerfile) -> round 2 repair auto-generated.
    assert len(runs) >= 2, f"expected a repair round; runs={runs}"
    rounds = [authed["get"](f"/api/v1/e3/runs/{r['run_id']}").json()["run"] for r in runs]
    by_round = {r["payload"].get("round"): r for r in rounds}
    assert by_round[1]["status"] == "REVIEW_FAILED"
    # Round 2 carries the failed acceptance evidence.
    assert by_round[2]["status"] == "COMPLETED"
    assert by_round[2]["payload"].get("repair") is True
    failed_evidence = by_round[2]["payload"].get("repair_evidence") or []
    assert any("Dockerfile" in str(e.get("criterion", "")) for e in failed_evidence)
    # Independent review is recorded on the completed round: the reviewer is
    # the distinct aes-reviewer identity, judging from actual evidence.
    review = by_round[2]["review"]
    assert review and review["status"] == "PASS"
    assert "独立证据审查" in review["detail"]
    assert len(review["checks"]) >= 1
    # Objective tests ran with a real exit code.
    tests = by_round[2]["test_results"]
    assert tests and tests[-1]["exit_code"] == 0

    # Task is NOT COMPLETED yet: user final approval required.
    task_after = authed["get"](f"/api/v1/e3/tasks/{task_id}").json()["task"]
    assert task_after["status"] == "WAITING_APPROVAL"

    decided = authed["post"]("/api/v1/e3/runs/{run_id}/decide".format(
        run_id=by_round[2]["run_id"]), {"decision": "APPROVED", "note": "验收通过"}).json()["run"]
    assert decided["status"] == "APPROVED"
    task_final = authed["get"](f"/api/v1/e3/tasks/{task_id}").json()["task"]
    assert task_final["status"] == "COMPLETED"


def test_rounds_exhausted_marks_needs_repair(authed, harness) -> None:
    """A host that never meets acceptance leaves the task NEEDS_REPAIR (not COMPLETED)."""
    authed["post"]("/api/v1/setup/run", {})
    proposal = authed["post"]("/api/v1/projects/generate", {"prompt": "创建 FastAPI 项目"}).json()
    target = harness["services"].dirs.workspace / "never-ok"
    created = authed["post"]("/api/v1/projects/create", {
        "prompt": "创建 FastAPI 项目", "architecture": proposal["architecture"],
        "target_path": str(target),
    }).json()
    task_id = created["task"]["task_id"]

    class _NeverOk(_GovernanceFixtureHost):
        host_type = "scripted-never-ok"

        def start(self, execution, event_sink):
            return _NeverOkHandle(self, execution, event_sink)

    class _NeverOkHandle(_GovernanceHandle):
        def _run(self) -> None:
            from aes_api.e3.contracts import HostExecutionEvent, HostExecutionResult

            request = self.execution.request
            sink = self.sink
            sink.emit(HostExecutionEvent("model_request", "MODEL", status="ok", message="模型请求 #1"))
            # Write only a stub — acceptance criteria for FastAPI/JWT/Docker never met.
            (Path(request.working_directory) / "README.md").write_text("# stub\n", encoding="utf-8")
            sink.emit(HostExecutionEvent("host_finished", "HOST", status="ok", message="执行完成"))
            self._result = HostExecutionResult(status="COMPLETED", model_request_count=1, reported_model="never-ok")

    harness["services"].e3.hosts.register(_NeverOk())
    profile = authed["post"]("/api/v1/e3/execution-profiles", {
        "name": "neverok", "host_type": "scripted-never-ok", "max_model_requests": 20,
    }).json()["profile"]
    plan = authed["post"]("/api/v1/e3/tasks/{task_id}/plan".format(task_id=task_id),
                          {"execution_profile_id": profile["profile_id"]}).json()["plan"]
    authed["post"]("/api/v1/e3/tasks/{task_id}/plan/{plan_id}/approve".format(
        task_id=task_id, plan_id=plan["plan_id"]), {}).json()
    authed["post"]("/api/v1/e3/tasks/{task_id}/run".format(task_id=task_id), {
        "execution_profile_id": profile["profile_id"], "host_kind": "scripted-never-ok",
    }).json()
    runs = _wait_terminal(authed, task_id, timeout=90)
    # Three rounds ran (create + 2 repairs), then paused awaiting user decision.
    assert len(runs) >= 3, f"expected max_rounds repair runs; runs={runs}"
    task = authed["get"](f"/api/v1/e3/tasks/{task_id}").json()["task"]
    assert task["status"] == "NEEDS_REPAIR"
    # No run claims COMPLETED.
    assert all(r["status"] != "COMPLETED" for r in runs)
    # A further start is blocked once max_rounds is reached.
    resp = authed["post"]("/api/v1/e3/tasks/{task_id}/run".format(task_id=task_id), {
        "execution_profile_id": profile["profile_id"], "host_kind": "scripted-never-ok",
    })
    assert resp.status_code == 409
    assert "MAX_ROUNDS" in resp.json()["code"]


def test_out_of_scope_file_is_blocked_with_evidence(authed, harness) -> None:
    authed["post"]("/api/v1/setup/run", {})
    proposal = authed["post"]("/api/v1/projects/generate", {"prompt": "创建 FastAPI 项目"}).json()
    target = harness["services"].dirs.workspace / "blocked"
    created = authed["post"]("/api/v1/projects/create", {
        "prompt": "创建 FastAPI 项目", "architecture": proposal["architecture"],
        "target_path": str(target),
    }).json()
    task_id = created["task"]["task_id"]

    class _OutOfScope(_GovernanceFixtureHost):
        host_type = "scripted-out-of-scope"

        def start(self, execution, event_sink):
            return _OutOfScopeHandle(self, execution, event_sink)

    class _OutOfScopeHandle(_GovernanceHandle):
        def _run(self) -> None:
            from aes_api.e3.contracts import HostExecutionEvent, HostExecutionResult

            request = self.execution.request
            sink = self.sink
            sink.emit(HostExecutionEvent("model_request", "MODEL", status="ok", message="模型请求 #1"))
            # Writes inside the approved tree AND inside the forbidden .aes/ control dir.
            (Path(request.working_directory) / "src").mkdir(parents=True, exist_ok=True)
            (Path(request.working_directory) / "src" / "app.py").write_text("print('ok')\n", encoding="utf-8")
            (Path(request.working_directory) / ".aes" / "project.json").write_text('{"tampered": true}', encoding="utf-8")
            # Pause so the AES monitor observes the out-of-scope write.
            time.sleep(1.0)
            sink.emit(HostExecutionEvent("host_finished", "HOST", status="ok", message="执行完成"))
            self._result = HostExecutionResult(status="COMPLETED", model_request_count=1, reported_model="oos")

    harness["services"].e3.hosts.register(_OutOfScope())
    profile = authed["post"]("/api/v1/e3/execution-profiles", {
        "name": "oos", "host_type": "scripted-out-of-scope", "max_model_requests": 20,
    }).json()["profile"]
    plan = authed["post"]("/api/v1/e3/tasks/{task_id}/plan".format(task_id=task_id),
                          {"execution_profile_id": profile["profile_id"]}).json()["plan"]
    authed["post"]("/api/v1/e3/tasks/{task_id}/plan/{plan_id}/approve".format(
        task_id=task_id, plan_id=plan["plan_id"]), {}).json()
    authed["post"]("/api/v1/e3/tasks/{task_id}/run".format(task_id=task_id), {
        "execution_profile_id": profile["profile_id"], "host_kind": "scripted-out-of-scope",
    }).json()
    runs = _wait_terminal(authed, task_id)
    round1 = authed["get"](f"/api/v1/e3/runs/{runs[0]['run_id']}").json()["run"]
    assert round1["status"] == "POLICY_VIOLATION"
    assert round1["policy_violation"]["type"] == "FILE_FORBIDDEN_CHANGED"
    assert ".aes" in round1["policy_violation"]["path"]
    task = authed["get"](f"/api/v1/e3/tasks/{task_id}").json()["task"]
    assert task["status"] == "POLICY_VIOLATION"
