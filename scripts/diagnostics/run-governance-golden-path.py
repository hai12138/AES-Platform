"""S13 Agent Governance — real golden path (Claude Code, budget-limited).

Runs the FULL governance loop against a real Coding Agent:

    natural language -> AES architecture + milestones + acceptance
    -> user approval -> controlled Task -> AES dispatches real Coding Agent
    -> file/command/budget supervision -> objective tests -> independent
    evidence-based review -> automatic repair rounds (max 3) -> user final
    approval.

Budget (per the S13 goal): max_rounds=3, max_model_requests_per_round=20,
allow_paid_overage=false, git_commit=false, git_push=false.

This DOES call a real (paid) model through the configured provider. It is
authorized by the S13 Agent Governance goal as the single budget-limited real
execution. It is NOT part of the automated test suite.
"""

from __future__ import annotations

import json
import os
import sys
import tempfile
import time
from pathlib import Path

from aes_api.project_generator import ProjectGeneratorService
from aes_api.services import build_product_services

GOLDEN_PROMPT = (
    "创建 FastAPI 用户认证项目，包含注册、登录、JWT、PostgreSQL、Docker、pytest 和 README。"
)

ENRICHED_FILES = [
    "pyproject.toml",
    "src/app/__init__.py",
    "src/app/main.py",
    "src/app/auth.py",
    "src/app/models.py",
    "src/app/database.py",
    "src/app/config.py",
    "tests/test_smoke.py",
    "tests/test_auth.py",
    "README.md",
    "Dockerfile",
    "docker-compose.yml",
    ".gitignore",
]

ENRICHED_STEPS = [
    "创建项目骨架：pyproject.toml（fastapi/uvicorn/pyjwt/sqlalchemy/psycopg2-binary/httpx/pytest）、src/app 包结构",
    "实现 src/app/config.py：从环境变量读取 SECRET_KEY / DATABASE_URL",
    "实现 src/app/database.py：SQLAlchemy engine 与 Base",
    "实现 src/app/models.py：User 模型（id/username/password_hash）",
    "实现 src/app/auth.py：密码哈希（pbkdf2）与 JWT 签发/校验（HS256）",
    "实现 src/app/main.py：FastAPI 应用，包含 GET /health、POST /auth/register、POST /auth/login",
    "编写 tests/test_smoke.py 与 tests/test_auth.py（离线、mock，不访问真实网络）",
    "编写 README.md：说明环境变量、运行方式（uv run uvicorn app.main:app）、Docker 运行",
    "提供 Dockerfile 与 docker-compose.yml（含 postgres:16 服务）",
]

TERMINAL_RUN = {"COMPLETED", "REVIEW_FAILED", "FAILED", "POLICY_VIOLATION",
                "BUDGET_EXHAUSTED", "CANCELLED", "APPROVED", "REJECTED"}


def _dump(path: Path, data: dict) -> None:
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2, default=str), encoding="utf-8")


def main() -> int:
    root = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(tempfile.mkdtemp(prefix="aes-golden-"))
    install = root / "install"
    out_dir = root / "golden-output"
    out_dir.mkdir(parents=True, exist_ok=True)

    services = build_product_services(install_root=install)
    services.setup_run(mode="standard")
    e3 = services.e3

    base_url = os.environ.get("ANTHROPIC_BASE_URL", "")
    model = os.environ.get("ANTHROPIC_MODEL", "deepseek-v4-flash[1M]")
    if not base_url or not os.environ.get("ANTHROPIC_AUTH_TOKEN"):
        print("ERROR: ANTHROPIC_BASE_URL / ANTHROPIC_AUTH_TOKEN not configured")
        return 2

    # ---- configure generic provider + execution profile -------------------
    e3.save_provider_config({
        "provider_type": "openai-compatible",
        "profile_id": "custom-openai",
        "base_url": base_url,
        "model": model,
        "use_env_key": True,
        "env_var": "ANTHROPIC_AUTH_TOKEN",
    })
    profile = e3.create_execution_profile({
        "name": "claude-real-golden",
        "host_type": "claude-code",
        "provider_type": "openai-compatible",
        "provider_profile": "custom-openai",
        "model": model,
        "max_model_requests": 20,
        "allow_paid_overage": False,
    })

    # ---- AES designs the spec (architecture + milestones + acceptance) ----
    gen = ProjectGeneratorService(services)
    proposal = gen.generate_architecture(GOLDEN_PROMPT, profile["profile_id"])
    arch = proposal["architecture"]
    arch["directory_structure"] = ENRICHED_FILES
    arch["implementation_steps"] = ENRICHED_STEPS
    print(f"[golden] architecture source={proposal['source']} milestones={len(arch['milestones'])} acceptance={len(arch['acceptance_criteria'])}")

    # ---- user approves architecture -> AES creates controlled task --------
    target = services.dirs.workspace / "fastapi-auth-golden"
    created = gen.create_project(GOLDEN_PROMPT, arch, str(target), profile["profile_id"])
    task_id = created["task"]["task_id"]
    print(f"[golden] controlled task {task_id} (files_allowed={created['task']['files_allowed']})")

    # ---- user approves plan -> AES dispatches the real Coding Agent -------
    plan = e3.generate_plan(task_id, profile["profile_id"])
    e3.approve_plan(task_id, plan["plan_id"])
    run = e3.start_run(task_id, profile["profile_id"], host_kind="claude-code")
    print(f"[golden] run {run['run_id']} started (round 1, claude-code)")

    # ---- supervisor loop runs (create + up to 2 repair/continuation rounds) ---
    deadline = time.time() + 1500
    while time.time() < deadline:
        time.sleep(4)
        task_now = e3.get_task(task_id)
        runs = task_now["runs"]
        active = [r for r in runs if r["status"] == "RUNNING"]
        all_runs_done = bool(runs) and all(r["status"] in TERMINAL_RUN for r in runs)
        # Final states: user approval awaited, completed, or a hard pause.
        if not active and task_now["status"] in (
            "WAITING_APPROVAL", "COMPLETED", "POLICY_VIOLATION", "BUDGET_EXHAUSTED", "FAILED",
        ):
            break
        # Rounds exhausted -> NEEDS_REPAIR with all runs terminal.
        if not active and task_now["status"] == "NEEDS_REPAIR" and all_runs_done:
            break
    else:
        print("[golden] TIMEOUT waiting for supervision")
        return 1

    # ---- gather evidence ---------------------------------------------------
    task = e3.get_task(task_id)
    rounds: list[dict] = []
    for r in task["runs"]:
        full = e3.get_run(r["run_id"])
        rounds.append({
            "run_id": r["run_id"],
            "round": (full["payload"] or {}).get("round"),
            "repair": (full["payload"] or {}).get("repair"),
            "status": full["status"],
            "model_requests": full["model_request_count"],
            "changed_files": (full["diff_summary"] or {}).get("changed_files", []),
            "policy_violation": full["policy_violation"],
            "tests": full["test_results"],
            "review": full["review"],
        })

    summary = {
        "prompt": GOLDEN_PROMPT,
        "profile": {"host_type": profile["host_type"], "max_model_requests": profile["max_model_requests"],
                    "allow_paid_overage": profile["allow_paid_overage"]},
        "architecture_source": proposal["source"],
        "milestones": arch["milestones"],
        "acceptance_criteria": arch["acceptance_criteria"],
        "target": str(target),
        "task_status": task["status"],
        "rounds": rounds,
    }
    _dump(out_dir / "golden-summary.json", summary)
    _dump(out_dir / "architecture.json", arch)

    print(json.dumps(summary, ensure_ascii=False, indent=2, default=str))
    print(f"\n[golden] task_status={task['status']}")
    print(f"[golden] target={target}")
    print(f"[golden] output={out_dir}")
    return 0 if task["status"] == "WAITING_APPROVAL" else 1


if __name__ == "__main__":
    raise SystemExit(main())
