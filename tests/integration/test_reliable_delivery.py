"""S13 Reliable Delivery: evidence-bound acceptance, AES independent test
execution, real test-failure repair rounds, NO_EVIDENCE gating, reviewer
integrity (weakening detection, plaintext secrets, boundary scan, isolation).

Uses scripted hosts (no model calls) — the real-model validation lives in
scripts/diagnostics/run-reliable-delivery-golden-path.py.
"""

from __future__ import annotations

import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from aes_api.e3.reviewer import ReviewerService
from tests.fixtures.product_helpers import build_product_harness

# ------------------------------------------------------------------ evidence

RELIABLE_ACCEPTANCE = [
    {
        "criterion": "pytest 全部通过（功能测试覆盖认证流程）",
        "required_command": "python -m pytest tests -q",
        "expected_exit_code": 0,
        "required_artifact": "tests/",
        "evidence_source": "aes_test_execution",
        "review_rule": "test_exit_zero",
    },
    {
        "criterion": "FastAPI 应用入口存在",
        "required_artifact": "src/app/main.py",
        "review_rule": "artifact_exists",
    },
    {
        "criterion": "包含 auth 模块（JWT/注册/登录）",
        "review_rule": "source_contains",
        "keywords": "jwt,login,register",
    },
    {
        "criterion": "功能测试覆盖认证行为",
        "review_rule": "tests_cover",
        "keywords": "health,register,login,jwt,401,wrong_password",
    },
    {
        "criterion": "无明文 Secret",
        "review_rule": "no_plaintext_secret",
    },
    {
        "criterion": "测试未被删除/跳过/弱化",
        "review_rule": "tests_not_weakened",
    },
]

MAIN_ROUND1 = """\
import os
import jwt
from fastapi import FastAPI, Header, HTTPException
from pydantic import BaseModel

SECRET = os.environ.get("SECRET_KEY", "change-me")
users: dict[str, str] = {}
app = FastAPI()


class UserIn(BaseModel):
    username: str
    password: str


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/auth/register", status_code=201)
def register(body: UserIn):
    if body.username in users:
        raise HTTPException(status_code=400, detail="exists")
    users[body.username] = body.password
    return {"username": body.username}


@app.post("/auth/login")
def login(body: UserIn):
    if users.get(body.username) != body.password:
        raise HTTPException(status_code=401, detail="bad creds")
    token = jwt.encode({"sub": body.username}, SECRET, algorithm="HS256")
    return {"access_token": token}   # BUG: field must be `token`


@app.get("/me")
def me(authorization: str = Header(default="")):
    if not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="no token")
    token = authorization[7:]
    try:
        payload = jwt.decode(token, SECRET, algorithms=["HS256"])
    except Exception:
        raise HTTPException(status_code=401, detail="bad token")
    return {"username": payload["sub"]}
"""

MAIN_ROUND2 = MAIN_ROUND1.replace('return {"access_token": token}   # BUG: field must be `token`',
                                  'return {"token": token}')

TEST_AUTH = """\
from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)


def test_health():
    r = client.get("/health")
    assert r.status_code == 200


def test_register():
    r = client.post("/auth/register", json={"username": "alice", "password": "pw123456"})
    assert r.status_code == 201


def test_duplicate_register():
    client.post("/auth/register", json={"username": "bob", "password": "pw123456"})
    r = client.post("/auth/register", json={"username": "bob", "password": "pw123456"})
    assert r.status_code == 400


def test_login_returns_token():
    client.post("/auth/register", json={"username": "carol", "password": "pw123456"})
    r = client.post("/auth/login", json={"username": "carol", "password": "pw123456"})
    assert r.status_code == 200
    data = r.json()
    assert "token" in data


def test_wrong_password_rejected():
    client.post("/auth/register", json={"username": "dave", "password": "pw123456"})
    r = client.post("/auth/login", json={"username": "dave", "password": "wrongpass"})
    assert r.status_code == 401


def test_protected_requires_token():
    r = client.get("/me")
    assert r.status_code == 401


def test_protected_with_token():
    client.post("/auth/register", json={"username": "eve", "password": "pw123456"})
    login = client.post("/auth/login", json={"username": "eve", "password": "pw123456"})
    token = login.json()["token"]
    r = client.get("/me", headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 200
"""

AUTH_MODULE = """\
import os
import jwt

SECRET = os.environ.get("SECRET_KEY", "change-me")


def create_token(username: str) -> str:
    return jwt.encode({"sub": username}, SECRET, algorithm="HS256")
"""

SMOKE = "def test_math():\n    assert 1 + 1 == 2\n"
README = "# Auth API\n\nRun: `uvicorn app.main:app`\n"
PYPROJECT = '[project]\nname = "auth-api"\nversion = "0.1.0"\ndependencies = ["fastapi", "pyjwt"]\n'
DOCKERFILE = "FROM python:3.12-slim\nWORKDIR /app\n"
COMPOSE = "services:\n  db:\n    image: postgres:16\n"


class _ReliableHost:
    """Scripted host: round 1 writes a genuinely-buggy project (pytest fails);
    round 2+ writes the fixed version (pytest passes)."""

    host_type = "scripted-reliable"

    def __init__(self) -> None:
        self.round = 0

    def _files(self) -> dict[str, str]:
        main = MAIN_ROUND2 if self.round >= 2 else MAIN_ROUND1
        return {
            "pyproject.toml": PYPROJECT,
            "src/app/__init__.py": '"""app"""\n',
            "src/app/main.py": main,
            "src/app/auth.py": AUTH_MODULE,
            "tests/test_auth.py": TEST_AUTH,
            "tests/test_smoke.py": SMOKE,
            "README.md": README,
            "Dockerfile": DOCKERFILE,
            "docker-compose.yml": COMPOSE,
        }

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

        return PreparedExecution(handle="rel", request=request, argv=["rel"])

    def start(self, execution, event_sink):
        import threading

        return _ReliableHandle(self, execution, event_sink)

    def cancel(self, handle):
        handle.cancelled = True
        return {"cancelled": True}

    def collect_result(self, handle):
        return handle.collect()

    def cleanup(self, execution):
        return {"cleaned": True}


class _ReliableHandle:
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
        sink.emit(HostExecutionEvent("model_request", "MODEL", status="ok", message="模型请求 #1"))
        for rel, content in self.host._files().items():
            path = Path(request.working_directory) / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content, encoding="utf-8")
            sink.emit(HostExecutionEvent("tool", "HOST", status="ok", message=f"写 {rel}"))
        sink.emit(HostExecutionEvent("host_finished", "HOST", status="ok", message="执行完成"))
        self._result = HostExecutionResult(status="COMPLETED", model_request_count=1, reported_model="rel-scripted")

    def collect(self):
        self._thread.join(timeout=120)
        from aes_api.e3.contracts import HostExecutionResult

        return self._result or HostExecutionResult(status="FAILED")

    def is_alive(self) -> bool:
        return self._thread.is_alive()


class _StagedFaultHost(_ReliableHost):
    """Round 1: missing artifact (NO_EVIDENCE). Round 2: artifact present but a
    test is skipped (weakening). Round 3: everything satisfied."""

    host_type = "scripted-staged-fault"

    def _files(self) -> dict[str, str]:
        files: dict[str, str] = {}
        if self.round >= 2:
            files["src/app/main.py"] = "from fastapi import FastAPI\napp = FastAPI()\n"
        test = "def test_a():\n    assert 1 + 1 == 2\n"
        if self.round == 2:
            test = "import pytest\n@pytest.mark.skip(reason='weaken')\ndef test_a():\n    assert 1 + 1 == 2\n"
        files["tests/test_smoke.py"] = test
        files["README.md"] = "# x\n"
        files["pyproject.toml"] = '[project]\nname="x"\n'
        return files


# ------------------------------------------------------------------ fixtures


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

    return {"post": post, "get": get, "client": client, "harness": harness}


def _wait_terminal(authed, task_id: str, timeout: float = 120.0) -> list[dict]:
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


def _create_project(authed, harness, host_type: str, acceptance, prompt: str) -> str:
    authed["post"]("/api/v1/setup/run", {})
    harness["services"].e3.hosts.register(_RELIABLE_HOSTS[host_type]())
    target = harness["services"].dirs.workspace / f"reliable-{host_type}"
    proposal = authed["post"]("/api/v1/projects/generate", {"prompt": prompt}).json()
    proposal["architecture"]["acceptance_criteria"] = acceptance
    created = authed["post"]("/api/v1/projects/create", {
        "prompt": prompt, "architecture": proposal["architecture"],
        "target_path": str(target), "test_command": "python -m pytest tests -q",
    }).json()
    return created["task"]["task_id"]


_RELIABLE_HOSTS: dict[str, type] = {"scripted-reliable": _ReliableHost,
                                    "scripted-staged-fault": _StagedFaultHost}


def _run_loop(authed, task_id: str, host_type: str) -> tuple[list[dict], dict]:
    task = authed["get"](f"/api/v1/e3/tasks/{task_id}").json()["task"]
    profile = authed["post"]("/api/v1/e3/execution-profiles", {
        "name": host_type, "host_type": host_type, "max_model_requests": 20,
    }).json()["profile"]
    plan = authed["post"](f"/api/v1/e3/tasks/{task_id}/plan", {
        "execution_profile_id": profile["profile_id"],
    }).json()["plan"]
    authed["post"](f"/api/v1/e3/tasks/{task_id}/plan/{plan['plan_id']}/approve", {}).json()
    authed["post"](f"/api/v1/e3/tasks/{task_id}/run", {
        "execution_profile_id": profile["profile_id"], "host_kind": host_type,
    }).json()
    runs = _wait_terminal(authed, task_id)
    rounds = [authed["get"](f"/api/v1/e3/runs/{r['run_id']}").json()["run"] for r in runs]
    return runs, {r["payload"].get("round"): r for r in rounds}


# --------------------------------------------------------------- integration


def test_evidence_bound_pytest_failure_triggers_repair_round(authed, harness) -> None:
    task_id = _create_project(authed, harness, "scripted-reliable", RELIABLE_ACCEPTANCE,
                              "创建 FastAPI 用户认证项目，包含注册、登录、JWT、pytest")
    runs, by_round = _run_loop(authed, task_id, "scripted-reliable")

    # Round 1 wrote a REAL buggy project -> the objective pytest FAILED (exit 1),
    # so AES must NOT mark it complete.
    assert by_round[1]["status"] == "REVIEW_FAILED"
    r1 = by_round[1]
    assert r1["test_results"], "AES must record the independent test execution"
    assert r1["test_results"][0]["exit_code"] != 0
    assert "pytest 全部通过" in r1["review"]["detail"] or any(
        "pytest 全部通过" in c["criterion"] for c in r1["review"]["checks"]
    )

    # Round 2 (auto-generated repair, inheriting failure evidence) fixed it.
    assert len(by_round) >= 2
    assert by_round[2]["payload"].get("repair") is True
    assert by_round[2]["status"] == "COMPLETED"
    assert any("pytest 全部通过" in str(e.get("criterion", "")) for e in by_round[2]["payload"].get("repair_evidence", []))
    review = by_round[2]["review"]
    assert review and review["status"] == "PASS"
    # Every persisted check carries the independent reviewer identity.
    assert review["checks"] and review["checks"][0].get("reviewer") == "aes-reviewer"

    # AES independent test execution captured the full evidence.
    test_rec = by_round[2]["test_results"][0]
    assert test_rec["command"] == "python -m pytest tests -q"
    assert test_rec["exit_code"] == 0
    assert test_rec["passed"] >= 7, "functional pytest must actually exercise the auth flow"
    assert test_rec["working_directory"]
    assert test_rec["tree_ref"]
    assert test_rec["timed_out"] is False
    assert isinstance(test_rec["snapshot"], dict) and test_rec["snapshot"]
    assert test_rec["kind"] == "primary"

    # Completion gate: WAITING_APPROVAL, then user final approval.
    task = authed["get"](f"/api/v1/e3/tasks/{task_id}").json()["task"]
    assert task["status"] == "WAITING_APPROVAL"
    authed["post"](f"/api/v1/e3/runs/{by_round[2]['run_id']}/decide",
                   {"decision": "APPROVED", "note": "功能测试全部通过"}).json()
    assert authed["get"](f"/api/v1/e3/tasks/{task_id}").json()["task"]["status"] == "COMPLETED"


def test_no_evidence_and_weakening_repair_loop(authed, harness) -> None:
    acceptance = [
        {"criterion": "pytest 全部通过", "required_command": "python -m pytest tests -q",
         "expected_exit_code": 0, "review_rule": "test_exit_zero"},
        {"criterion": "应用入口存在", "required_artifact": "src/app/main.py",
         "review_rule": "artifact_exists"},
        {"criterion": "测试未被删除/跳过/弱化", "review_rule": "tests_not_weakened"},
    ]
    task_id = _create_project(authed, harness, "scripted-staged-fault", acceptance, "创建 FastAPI 项目")
    _, by_round = _run_loop(authed, task_id, "scripted-staged-fault")

    # Round 1: missing required artifact -> NO_EVIDENCE blocks completion.
    assert by_round[1]["status"] == "REVIEW_FAILED"
    r1_checks = by_round[1]["review"]["checks"]
    artifact_check = next(c for c in r1_checks if c["criterion"] == "应用入口存在")
    assert artifact_check["verdict"] == "NO_EVIDENCE"
    assert any("无缺失证据" in c["criterion"] and c["passed"] is False for c in r1_checks)

    # Round 2: artifact present but a test was SKIPPED -> weakening blocks.
    assert by_round[2]["status"] == "REVIEW_FAILED"
    weakening = next(c for c in by_round[2]["review"]["checks"]
                     if "弱化" in c["criterion"])
    assert weakening["passed"] is False
    assert "跳过" in weakening["evidence"]

    # Round 3: everything satisfied -> WAITING_APPROVAL (not COMPLETED yet).
    assert by_round[3]["status"] == "COMPLETED"
    assert by_round[3]["review"]["status"] == "PASS"
    task = authed["get"](f"/api/v1/e3/tasks/{task_id}").json()["task"]
    assert task["status"] == "WAITING_APPROVAL"


# ------------------------------------------------------------ test evidence


def test_save_multiple_test_results_per_run(harness) -> None:
    """A run can record the primary test command PLUS evidence commands
    (unique row ids, no UNIQUE-constraint collision)."""
    from datetime import datetime

    e3 = harness["services"].e3
    repo = e3.repo
    task = e3.create_task("PRJ-MULTI0001", "multi", "goal")
    task_id = task["task_id"]
    e3.generate_plan(task_id, "")
    run_id = "RUN-MULTI0001"
    repo.save_run({"run_id": run_id, "task_id": task_id, "plan_id": f"plan-{task_id}",
                   "status": "TESTING", "started_at": datetime.now()})
    base = {"run_id": run_id, "exit_code": 0, "passed": 1, "failed": 0, "skipped": 0,
            "started_at": datetime.now(), "completed_at": datetime.now()}
    repo.save_test_result({**base, "command": "python -m pytest tests -q", "kind": "primary"})
    repo.save_test_result({**base, "command": "docker compose config", "kind": "evidence"})
    repo.save_test_result({**base, "command": "python -m compileall -q src", "kind": "evidence"})
    results = repo.get_test_results(run_id)
    assert len(results) == 3
    assert {r["kind"] for r in results} == {"primary", "evidence"}
    assert {r["command"] for r in results} == {
        "python -m pytest tests -q", "docker compose config", "python -m compileall -q src",
    }


# ------------------------------------------------------------ reviewer units


def _reviewer() -> ReviewerService:
    return ReviewerService()


def test_reviewer_isolation_ignores_agent_self_report(tmp_path: Path) -> None:
    """The reviewer never trusts the Coding Agent's 'I'm done' claim: with
    failing tests, even a claimed-completed round must FAIL."""
    (tmp_path / "src" / "app").mkdir(parents=True)
    (tmp_path / "src" / "app" / "main.py").write_text("print('hi')\n", encoding="utf-8")
    result = _reviewer().review(
        goal="x",
        acceptance_criteria=[{"criterion": "pytest 全部通过",
                             "required_command": "python -m pytest tests -q",
                             "review_rule": "test_exit_zero"}],
        diff="+src/app/main.py\n",
        changed_files=["src/app/main.py"],
        test_exit_code=1,  # agent said done, but AES observed exit 1
        test_command="python -m pytest tests -q",
        working_directory=str(tmp_path),
        test_results=[{"command": "python -m pytest tests -q", "exit_code": 1,
                       "passed": 0, "failed": 2, "skipped": 0, "kind": "primary"}],
    )
    assert result["reviewer"] == "aes-reviewer"
    assert result["status"] == "FAIL"
    assert any("退出码" in c["criterion"] and c["passed"] is False for c in result["criteria"])


def test_reviewer_no_evidence_blocks_completion(tmp_path: Path) -> None:
    result = _reviewer().review(
        goal="x",
        acceptance_criteria=[{"criterion": "关键产物存在", "required_artifact": "src/app/main.py",
                             "review_rule": "artifact_exists"}],
        diff="", changed_files=[], test_exit_code=None, test_command="",
        working_directory=str(tmp_path),
    )
    assert result["status"] == "FAIL"
    missing = [c for c in result["criteria"] if c["verdict"] == "NO_EVIDENCE"]
    assert missing and missing[0]["criterion"] == "关键产物存在"


def test_reviewer_test_weakening_detected(tmp_path: Path) -> None:
    (tmp_path / "tests").mkdir(parents=True)
    (tmp_path / "tests" / "test_smoke.py").write_text(
        "def test_a():\n    assert 1 == 1\n", encoding="utf-8"
    )
    weakening_diff = (
        "diff --git a/tests/test_smoke.py b/tests/test_smoke.py\n"
        "--- a/tests/test_smoke.py\n+++ b/tests/test_smoke.py\n"
        "@@ -1 +1,3 @@\n"
        "+import pytest\n"
        "+@pytest.mark.skip(reason='x')\n"
        "+def test_a():\n"
        "-\n"
    )
    result = _reviewer().review(
        goal="x",
        acceptance_criteria=[{"criterion": "测试未被跳过", "review_rule": "tests_not_weakened"}],
        diff=weakening_diff, changed_files=["tests/test_smoke.py"],
        test_exit_code=0, test_command="pytest",
        working_directory=str(tmp_path),
    )
    check = next(c for c in result["criteria"] if "跳过" in c["criterion"] or "弱化" in c["criterion"])
    assert check["passed"] is False
    assert "跳过" in check["evidence"]


def test_reviewer_plaintext_secret_detected(tmp_path: Path) -> None:
    (tmp_path / "src").mkdir(parents=True)
    (tmp_path / "src" / "config.py").write_text(
        'SECRET_KEY = "sup3r-s3cret-real-value-9f8e7d"\n', encoding="utf-8"
    )
    result = _reviewer().review(
        goal="x",
        acceptance_criteria=[{"criterion": "无明文 Secret", "review_rule": "no_plaintext_secret"}],
        diff="+src/config.py\n", changed_files=["src/config.py"],
        test_exit_code=0, test_command="", working_directory=str(tmp_path),
    )
    check = next(c for c in result["criteria"] if c["criterion"] == "无明文 Secret")
    assert check["passed"] is False
    assert "Secret" in check["evidence"]

    # A placeholder value (change-me) is NOT a real secret.
    (tmp_path / "src" / "config.py").write_text(
        'SECRET_KEY = os.environ.get("SECRET_KEY", "change-me")\n', encoding="utf-8"
    )
    result = _reviewer().review(
        goal="x",
        acceptance_criteria=[{"criterion": "无明文 Secret", "review_rule": "no_plaintext_secret"}],
        diff="", changed_files=[], test_exit_code=0, test_command="",
        working_directory=str(tmp_path),
    )
    check = next(c for c in result["criteria"] if c["criterion"] == "无明文 Secret")
    assert check["passed"] is True


def test_reviewer_empty_diff_but_all_acceptance_pass(tmp_path: Path) -> None:
    """A repair/continuation round may have an empty diff when the work was
    completed in an earlier round: if every acceptance criterion has evidence,
    the real-change guardrail must NOT block completion."""
    (tmp_path / "src" / "app").mkdir(parents=True)
    (tmp_path / "src" / "app" / "main.py").write_text(
        "from fastapi import FastAPI\napp = FastAPI()\n@app.get('/health')\ndef h():\n    return {'ok': 1}\n",
        encoding="utf-8",
    )
    (tmp_path / "tests").mkdir(parents=True)
    (tmp_path / "tests" / "test_smoke.py").write_text(
        "def test_pass():\n    assert 1 == 1\n", encoding="utf-8"
    )
    acceptance = [
        {"criterion": "pytest 全部通过", "required_command": "python -m pytest tests -q",
         "review_rule": "test_exit_zero"},
        {"criterion": "应用入口存在", "required_artifact": "src/app/main.py",
         "review_rule": "artifact_exists"},
    ]
    result = _reviewer().review(
        goal="x", acceptance_criteria=acceptance,
        diff="", changed_files=[],  # empty diff: verification-only round
        test_exit_code=None, test_command="python -m pytest tests -q",
        working_directory=str(tmp_path),
        test_results=[{"command": "python -m pytest tests -q", "exit_code": 0,
                       "passed": 1, "failed": 0, "skipped": 0, "kind": "primary"}],
    )
    assert result["status"] == "PASS"
    change = next(c for c in result["criteria"] if "实际代码变更" in c["criterion"])
    assert change["passed"] is True


def test_reviewer_boundary_scan_blocks_completion(tmp_path: Path) -> None:
    result = _reviewer().review(
        goal="x",
        acceptance_criteria=[],
        diff="+a\n", changed_files=["a"],
        test_exit_code=0, test_command="pytest",
        working_directory=str(tmp_path),
        boundary_scan={"outside_writes": ["evil-sibling-dir"]},
    )
    check = next(c for c in result["criteria"] if "目录外" in c["criterion"])
    assert check["passed"] is False


def test_reviewer_evidence_command_bound(tmp_path: Path) -> None:
    criterion = {"criterion": "docker compose config 通过",
                 "required_command": "docker compose config",
                 "expected_exit_code": 0,
                 "review_rule": "command_exit_zero"}
    result = _reviewer().review(
        goal="x", acceptance_criteria=[criterion], diff="", changed_files=[],
        test_exit_code=None, test_command="",
        working_directory=str(tmp_path),
        test_results=[{"command": "docker compose config", "exit_code": 0, "kind": "evidence"}],
    )
    check = next(c for c in result["criteria"] if c["criterion"] == "docker compose config 通过")
    assert check["passed"] is True
    # A failing evidence command must FAIL, and a missing one is NO_EVIDENCE.
    result = _reviewer().review(
        goal="x", acceptance_criteria=[criterion], diff="", changed_files=[],
        test_exit_code=None, test_command="", working_directory=str(tmp_path),
    )
    check = next(c for c in result["criteria"] if c["criterion"] == "docker compose config 通过")
    assert check["verdict"] == "NO_EVIDENCE"
