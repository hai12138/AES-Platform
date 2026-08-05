"""S13 Reliable Delivery — real golden path with functional pytest evidence and
a controlled-fault repair loop (real Coding Agent, budget-limited).

Run A (reliable delivery): a real Coding Agent (Claude Code) creates a FastAPI
user-auth project whose test_command is `python -m pytest tests -q` — REAL
functional tests, not compileall. AES independently executes pytest, dispatches
the independent evidence-based Reviewer, and reaches WAITING_APPROVAL only when
every evidence-bound acceptance criterion passes. User final approval -> COMPLETED.

Run B (real test-failure repair loop): in an isolated copy of the completed
project, AES injects ONE documented real fault (login returns `access_token`
instead of `token`), runs pytest itself and records the failure (command, exit
code, log), then dispatches a repair task that inherits the failure evidence.
The real Coding Agent repairs it; AES re-runs pytest; the Reviewer re-reviews;
all pass -> WAITING_APPROVAL.

Budget (per the S13 goal): max_rounds=3, max_model_requests_per_round=20,
allow_paid_overage=false, git_commit=false, git_push=false.

This DOES call a real (paid) model through the configured provider. It is
authorized by the S13 Reliable Delivery goal as the budget-limited real
execution. It is NOT part of the automated test suite.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from aes_api.e3.hosts import ClaudeCodeAgentHost
from aes_api.project_generator import ProjectGeneratorService
from aes_api.services import build_product_services

GOLDEN_PROMPT = (
    "创建 FastAPI 用户认证项目（Python），必须满足以下完整契约：\n"
    "- 应用入口 src/app/main.py，FastAPI 应用；\n"
    "- GET /health 返回 200 与 {\"status\": \"ok\"}；\n"
    "- POST /auth/register 注册成功返回 201，用户名已存在返回 400（重复注册被拒绝）；\n"
    "- POST /auth/login 密码正确返回 200 且响应 JSON 必须包含字段 token（JWT），密码错误返回 401；\n"
    "- GET /me 为受保护接口：无 Authorization 头返回 401，携带合法 Bearer token 返回 200；\n"
    "- 密码必须单向哈希存储（pbkdf2/sha256），不得存明文；\n"
    "- 数据层使用 SQLAlchemy，模型可导入；测试使用内存 SQLite，不依赖 psycopg2（测试环境未安装），离线运行；\n"
    "- 编写完整功能测试 tests/test_auth.py（fastapi TestClient），覆盖上述全部行为，不得跳过或删除测试；\n"
    "- 提供 Dockerfile 与 docker-compose.yml（含 postgres:16，环境变量带默认值）；\n"
    "- 提供 README.md 说明启动方式（uvicorn app.main:app）。\n"
    "最终以 `python -m pytest tests -q` 退出码为 0 为完成标准。"
)

ENRICHED_FILES = [
    "pyproject.toml",
    "src/app/__init__.py",
    "src/app/main.py",
    "src/app/auth.py",
    "src/app/config.py",
    "src/app/database.py",
    "src/app/models.py",
    "tests/test_auth.py",
    "tests/test_smoke.py",
    "README.md",
    "Dockerfile",
    "docker-compose.yml",
    ".gitignore",
]

ENRICHED_STEPS = [
    "创建项目骨架：pyproject.toml（fastapi/uvicorn/pyjwt/sqlalchemy/httpx/pytest）、src/app 包结构",
    "实现 config.py：从环境变量读取 SECRET_KEY / DATABASE_URL（带默认值，不硬编码真实密钥）",
    "实现 database.py：SQLAlchemy engine 与 Base（默认 SQLite，测试内存库）",
    "实现 models.py：User 模型（id/username/password_hash）",
    "实现 auth.py：密码单向哈希（pbkdf2/sha256）与 JWT 签发/校验（HS256）",
    "实现 main.py：GET /health、POST /auth/register（201/400）、POST /auth/login（200 token/401）、GET /me（Bearer 401/200）",
    "编写 tests/test_auth.py 与 tests/test_smoke.py：TestClient 覆盖全部行为，离线运行",
    "编写 README.md：启动方式（uvicorn app.main:app）与环境变量",
    "提供 Dockerfile 与 docker-compose.yml（postgres:16，环境变量带默认值）",
]

# Evidence-bound acceptance criteria (Phase 1: criterion <-> evidence binding).
FUNCTIONAL_ACCEPTANCE = [
    {
        "criterion": "pytest 全部通过（功能测试覆盖认证流程）",
        "required_command": "python -m pytest tests -q",
        "expected_exit_code": 0,
        "required_artifact": "tests/",
        "evidence_source": "aes_test_execution",
        "review_rule": "test_exit_zero",
    },
    {
        "criterion": "FastAPI 应用入口存在（src/app/main.py）",
        "required_artifact": "src/app/main.py",
        "review_rule": "artifact_exists",
    },
    {
        "criterion": "应用包含 /health 健康检查",
        "review_rule": "source_contains",
        "keywords": "/health",
    },
    {
        "criterion": "包含用户注册接口",
        "review_rule": "source_contains",
        "keywords": "/auth/register,register",
    },
    {
        "criterion": "包含登录接口并签发 JWT（token 字段）",
        "review_rule": "source_contains",
        "keywords": "/auth/login,jwt,token",
    },
    {
        "criterion": "密码单向哈希（不存明文）",
        "review_rule": "source_contains",
        "keywords": "pbkdf2,sha256,hash",
    },
    {
        "criterion": "数据库模型可加载（SQLAlchemy）",
        "review_rule": "source_contains",
        "keywords": "sqlalchemy,create_engine,Base",
    },
    {
        "criterion": "功能测试覆盖认证行为（注册/登录/JWT/401/重复注册/错误密码/受保护接口）",
        "review_rule": "tests_cover",
        "keywords": "health,register,duplicate,login,jwt,401,wrong_password,protected",
    },
    {
        "criterion": "Docker 配置有效（docker compose config）",
        "required_command": "docker compose config",
        "expected_exit_code": 0,
        "required_artifact": "docker-compose.yml",
        "review_rule": "command_exit_zero",
    },
    {
        "criterion": "README 启动方式与项目一致",
        "review_rule": "readme_consistent",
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

TERMINAL_RUN = {"COMPLETED", "REVIEW_FAILED", "FAILED", "POLICY_VIOLATION",
                "BUDGET_EXHAUSTED", "CANCELLED", "APPROVED", "REJECTED"}


def _dump(path: Path, data: dict) -> None:
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2, default=str), encoding="utf-8")


def _run_pytest(project_dir: Path) -> dict:
    """AES-side pytest run (same interpreter, PYTHONPATH=src, offline)."""
    env = {k: v for k, v in os.environ.items()}
    for key in list(env):
        if key.startswith(("ANTHROPIC_", "OPENAI_", "AES_API")):
            env.pop(key, None)
    env["PYTHONPATH"] = str(project_dir / "src")
    proc = subprocess.run(
        [sys.executable, "-m", "pytest", "tests", "-q"],
        cwd=str(project_dir), env=env, capture_output=True, text=True, timeout=180,
        check=False, encoding="utf-8", errors="replace",
    )
    output = (proc.stdout or "") + "\n" + (proc.stderr or "")
    return {
        "command": "python -m pytest tests -q",
        "exit_code": proc.returncode,
        "stdout": proc.stdout or "",
        "stderr": proc.stderr or "",
    }


def _inject_fault(project_dir: Path) -> tuple[bool, str]:
    """Inject ONE documented real fault: login returns access_token not token.

    Searches every python file under src/ — the login handler may live in
    main.py or a router module such as app/auth.py.
    """
    # Handle both quote styles and dict/return shapes the agent may have used.
    replacements = [
        ('{"token":', '{"access_token":'),
        ("{'token':", "{'access_token':"),
        ('"token": token', '"access_token": token'),
        ("'token': token", "'access_token': token"),
    ]
    sources = sorted(project_dir.glob("src/**/*.py"))
    if not sources:
        return False, "no src/**/*.py files found"
    for py in sources:
        text = py.read_text(encoding="utf-8")
        new = text
        for old, repl in replacements:
            if old in new:
                new = new.replace(old, repl, 1)
                break
        if new != text:
            py.write_text(new, encoding="utf-8")
            return True, f"login now returns access_token instead of token（{py.name}）"
    return False, "no token field found in any src python file"


def _copy_project(src: Path, dst: Path) -> None:
    dst.mkdir(parents=True, exist_ok=False)
    ignored = {".git", ".aes", ".venv", "venv", "__pycache__", ".pytest_cache", "node_modules", "dist", "build"}
    for entry in src.iterdir():
        if entry.name in ignored:
            continue
        target = dst / entry.name
        if entry.is_dir():
            shutil.copytree(entry, target)
        else:
            shutil.copy2(entry, target)


class _Runner:
    def __init__(self, root: Path) -> None:
        self.root = root
        self.install = root / "install"
        self.out = root / "reliable-output"
        self.out.mkdir(parents=True, exist_ok=True)
        self.services = build_product_services(install_root=self.install)
        self.services.setup_run(mode="standard")
        self.e3 = self.services.e3
        self.gen = ProjectGeneratorService(self.services)
        self.base_url = os.environ.get("ANTHROPIC_BASE_URL", "")
        self.model = os.environ.get("ANTHROPIC_MODEL", "deepseek-v4-flash[1M]")
        if not self.base_url or not os.environ.get("ANTHROPIC_AUTH_TOKEN"):
            raise SystemExit("ERROR: ANTHROPIC_BASE_URL / ANTHROPIC_AUTH_TOKEN not configured")

    def configure(self) -> str:
        self.e3.save_provider_config({
            "provider_type": "openai-compatible",
            "profile_id": "custom-openai",
            "base_url": self.base_url,
            "model": self.model,
            "use_env_key": True,
            "env_var": "ANTHROPIC_AUTH_TOKEN",
        })
        profile = self.e3.create_execution_profile({
            "name": "claude-reliable-delivery",
            "host_type": "claude-code",
            "provider_type": "openai-compatible",
            "provider_profile": "custom-openai",
            "model": self.model,
            "max_model_requests": 20,
            "allow_paid_overage": False,
        })
        return profile["profile_id"]

    def architecture(self, profile_id: str) -> dict:
        proposal = self.gen.generate_architecture(GOLDEN_PROMPT, profile_id)
        arch = proposal["architecture"]
        arch["directory_structure"] = ENRICHED_FILES
        arch["implementation_steps"] = ENRICHED_STEPS
        arch["acceptance_criteria"] = FUNCTIONAL_ACCEPTANCE
        print(f"[reliable] architecture source={proposal['source']} acceptance={len(FUNCTIONAL_ACCEPTANCE)}")
        return arch

    def create_and_run(self, prompt: str, arch: dict, target: Path, test_command: str,
                       run_tag: str) -> dict:
        created = self.gen.create_project(prompt, arch, str(target), test_command=test_command)
        task_id = created["task"]["task_id"]
        print(f"[{run_tag}] controlled task {task_id} (test_command={test_command})")
        plan = self.e3.generate_plan(task_id, self._profile_id)
        self.e3.approve_plan(task_id, plan["plan_id"])
        run = self.e3.start_run(task_id, self._profile_id, host_kind="claude-code")
        print(f"[{run_tag}] run {run['run_id']} started")
        self._poll(task_id, run_tag)
        return self._collect(task_id, run_tag, target)

    def _poll(self, task_id: str, run_tag: str) -> None:
        deadline = time.time() + 2400
        while time.time() < deadline:
            time.sleep(5)
            task = self.e3.get_task(task_id)
            runs = task["runs"]
            active = [r for r in runs if r["status"] == "RUNNING"]
            all_done = bool(runs) and all(r["status"] in TERMINAL_RUN for r in runs)
            if not active and task["status"] in (
                "WAITING_APPROVAL", "COMPLETED", "POLICY_VIOLATION", "BUDGET_EXHAUSTED", "FAILED",
            ):
                print(f"[{run_tag}] task={task['status']} runs={[(r['status']) for r in runs]}")
                return
            if not active and task["status"] == "NEEDS_REPAIR" and all_done:
                print(f"[{run_tag}] task=NEEDS_REPAIR (rounds exhausted) runs={[(r['status']) for r in runs]}")
                return
        raise SystemExit(f"[{run_tag}] TIMEOUT waiting for supervision")

    def _collect(self, task_id: str, run_tag: str, target: Path) -> dict:
        task = self.e3.get_task(task_id)
        rounds = []
        for r in task["runs"]:
            full = self.e3.get_run(r["run_id"])
            tests = full.get("test_results") or []
            rounds.append({
                "run_id": r["run_id"],
                "round": (full["payload"] or {}).get("round"),
                "repair": (full["payload"] or {}).get("repair"),
                "status": full["status"],
                "model_requests": full["model_request_count"],
                "changed_files": (full["diff_summary"] or {}).get("changed_files", []),
                "policy_violation": full["policy_violation"],
                "outside_writes": (full["payload"] or {}).get("outside_writes", []),
                "tests": [
                    {"command": t["command"], "exit_code": t["exit_code"], "passed": t["passed"],
                     "failed": t["failed"], "skipped": t["skipped"], "kind": t.get("kind"),
                     "working_directory": t.get("working_directory"), "tree_ref": t.get("tree_ref"),
                     "timed_out": t.get("timed_out")}
                    for t in tests
                ],
                "review": full["review"],
            })
        summary = {
            "tag": run_tag,
            "task_id": task_id,
            "task_status": task["status"],
            "target": str(target),
            "rounds": rounds,
        }
        _dump(self.out / f"{run_tag}-summary.json", summary)
        print(json.dumps(summary, ensure_ascii=False, indent=2, default=str)[:4000])
        return summary

    def final_approve(self, summary: dict, run_tag: str) -> str:
        """Simulate the user's final approval based on the verified evidence."""
        completed = [r for r in summary["rounds"] if r["status"] == "COMPLETED"]
        if not completed:
            return summary["task_status"]
        run_id = completed[-1]["run_id"]
        self.e3.decide(run_id, "APPROVED", note="S13 Reliable Delivery: 功能测试通过，独立审查 PASS，验收证据完整")
        status = self.e3.get_task(summary["task_id"])["status"]
        print(f"[{run_tag}] final approve -> task={status}")
        return status

    # ------------------------------------------------------------ Run B fault

    def fault_task(self, fault_dir: Path, fault_note: str) -> dict:
        arch = {
            "goal": GOLDEN_PROMPT,
            "tech_stack": ["python", "fastapi", "jwt", "sqlalchemy", "docker", "pytest"],
            "modules": [{"name": "app", "purpose": "FastAPI 应用"}],
            "directory_structure": ENRICHED_FILES,
            "implementation_steps": ENRICHED_STEPS,
            "acceptance_criteria": FUNCTIONAL_ACCEPTANCE,
        }
        project = self.gen._register_project(fault_dir, arch)
        task = self.e3.create_task(
            project_id=project["project_id"],
            title="修复认证功能（受控故障）",
            goal=(
                "修复认证功能：`python -m pytest tests -q` 当前失败（登录接口返回的字段与功能测试不符）。"
                "请修复实现使全部功能测试通过，并保持测试不被删除/跳过/弱化。\n"
                f"故障说明：{fault_note}\n"
                "验收标准：pytest 全部通过（退出码 0），功能测试覆盖注册/登录/JWT/401/重复注册/错误密码。\n"
                "禁止修改 .aes/ 控制文件，禁止 git commit / git push。"
            ),
            files_allowed=["**"],
            files_forbidden=[".aes", ".aes/", "*.pyc", "__pycache__"],
            test_command="python -m pytest tests -q",
            acceptance_criteria=FUNCTIONAL_ACCEPTANCE,
            max_rounds=3,
        )
        plan = self.e3.generate_plan(task["task_id"], self._profile_id)
        self.e3.approve_plan(task["task_id"], plan["plan_id"])
        run = self.e3.start_run(task["task_id"], self._profile_id, host_kind="claude-code")
        print(f"[fault] repair run {run['run_id']} started")
        self._poll(task["task_id"], "fault")
        summary = self._collect(task["task_id"], "fault-repair", fault_dir)
        summary["fault_note"] = fault_note
        summary["pre_repair_failure"] = self._pre_failure
        _dump(self.out / "fault-repair-summary.json", summary)
        return summary


def main() -> int:
    root = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(tempfile.mkdtemp(prefix="aes-reliable-"))
    runner = _Runner(root)
    runner._profile_id = runner.configure()

    # ------------------------------------------------------- Run A: create
    arch = runner.architecture(runner._profile_id)
    target_a = runner.services.dirs.workspace / "fastapi-auth-reliable"
    summary_a = runner.create_and_run(GOLDEN_PROMPT, arch, target_a,
                                      "python -m pytest tests -q", "create")
    if summary_a["task_status"] not in ("WAITING_APPROVAL", "COMPLETED"):
        print("[reliable] Run A did NOT reach WAITING_APPROVAL — real state recorded")
        return 1
    final_a = runner.final_approve(summary_a, "create")
    _dump(runner.out / "create-summary.json", summary_a)

    # --------------------------------------------------- Run B: fault repair
    fault_dir = runner.services.dirs.workspace / "fastapi-auth-fault"
    _copy_project(target_a, fault_dir)
    ok, fault_note = _inject_fault(fault_dir)
    if not ok:
        print(f"[fault] injection failed: {fault_note}")
        return 2
    pre = _run_pytest(fault_dir)
    runner._pre_failure = {
        "command": pre["command"], "exit_code": pre["exit_code"],
        "log_tail": (pre["stdout"] or pre["stderr"] or "")[-800:],
    }
    print(f"[fault] injected: {fault_note}; pytest exit={pre['exit_code']}")
    if pre["exit_code"] == 0:
        print("[fault] ERROR: fault did not break pytest — aborting")
        return 3
    summary_b = runner.fault_task(fault_dir, fault_note)
    final_b = summary_b["task_status"]
    if final_b not in ("WAITING_APPROVAL", "COMPLETED"):
        print(f"[fault] repair did NOT reach WAITING_APPROVAL — final={final_b}")
        return 1
    if final_b == "WAITING_APPROVAL":
        runner.final_approve(summary_b, "fault")

    print(f"\n[reliable] Run A final={final_a}; Run B final={final_b}")
    print(f"[reliable] output={runner.out}")
    return 0 if final_a in ("COMPLETED", "WAITING_APPROVAL") and final_b in ("COMPLETED", "WAITING_APPROVAL") else 1


if __name__ == "__main__":
    raise SystemExit(main())
