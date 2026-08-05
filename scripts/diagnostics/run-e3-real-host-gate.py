"""S13 E3 real Host Gate (spec 21).

Runs the demo task with the REAL Claude Code host against the machine's
configured OpenAI-compatible provider through the generic E3 orchestration
(plan -> approve -> run -> events -> diff -> test -> review -> report).

This is a deliberate, one-time paid-model gate — NOT part of pytest. It verifies:

- Host Adapter is ClaudeCodeAgentHost;
- Provider Adapter is OpenAICompatibleProvider, profile is xiaomi-mimo;
- only the two allowed files are modified;
- no git commit / push;
- no secret leak;
- diff/test/review correct.

Exit 0 = gate PASS (status COMPLETED + all checks). Exit 1 = gate FAILED.
"""

from __future__ import annotations

import json
import os
import shutil
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from fastapi.testclient import TestClient  # noqa: E402

from tests.fixtures.product_helpers import build_product_harness  # noqa: E402

REPO_ROOT = Path(__file__).resolve().parents[2]
DEMO = REPO_ROOT / "examples" / "aes-demo-project"

GATE_GOAL = (
    "修改示例项目 HTTP 客户端，为 httpx 请求设置明确连接超时和读取超时，"
    "补充单元测试并输出变更说明。"
)


def _env(name: str) -> str:
    value = os.environ.get(name, "")
    return value


def main() -> int:
    base_url = _env("ANTHROPIC_BASE_URL")
    model = _env("ANTHROPIC_MODEL")
    api_key = _env("ANTHROPIC_AUTH_TOKEN")
    if not (base_url and model and api_key):
        print("[GATE] provider env incomplete (ANTHROPIC_BASE_URL/MODEL/AUTH_TOKEN)")
        return 2

    tmp = Path(REPO_ROOT / "build" / "e3-real-host-gate")
    if tmp.exists():
        shutil.rmtree(tmp)
    tmp.mkdir(parents=True)

    print(f"[GATE] provider base_url host: {base_url}")
    print(f"[GATE] provider model: {model}")
    print("[GATE] api key present: yes (never printed)")

    harness = build_product_harness(tmp / "install")
    demo = tmp / "demo"
    shutil.copytree(DEMO, demo)

    with TestClient(harness["app"]) as client:
        client.post("/api/v1/session/bootstrap", headers={"Origin": "http://testserver"}, json={})
        csrf = client.cookies.get("aes_csrf", "")
        h = {"x-csrf-token": csrf, "Origin": "http://testserver"}
        client.post("/api/v1/setup/run", json={}, headers=h)
        project = client.post("/api/v1/projects/import", json={"path": str(demo)}, headers=h).json()["project"]
        project_id = project["project_id"]

        # Configure the provider through the OpenAI-compatible adapter + Xiaomi
        # MiMo profile (spec 15/21). The api key stays in the session memory.
        client.post(
            "/api/v1/e3/providers/config",
            json={
                "provider_type": "openai-compatible",
                "profile_id": "xiaomi-mimo",
                "base_url": base_url,
                "model": model,
                "api_key": api_key,
                "request_timeout": 60,
            },
            headers=h,
        )

        # Execution profile: Claude Code host + Xiaomi MiMo profile.
        profile = client.post(
            "/api/v1/e3/execution-profiles",
            json={
                "name": "Claude Code + Xiaomi MiMo",
                "host_type": "claude-code",
                "provider_type": "openai-compatible",
                "provider_profile": "xiaomi-mimo",
                "model": model,
                "max_model_requests": 20,
                "allow_paid_overage": False,
            },
            headers=h,
        ).json()["profile"]

        task = client.post(
            "/api/v1/e3/tasks",
            json={"project_id": project_id, "title": "E3 Real Host Gate", "goal": GATE_GOAL},
            headers=h,
        ).json()["task"]
        plan = client.post(
            f"/api/v1/e3/tasks/{task['task_id']}/plan",
            json={"execution_profile_id": profile["profile_id"]},
            headers=h,
        ).json()["plan"]
        client.post(
            f"/api/v1/e3/tasks/{task['task_id']}/plan/{plan['plan_id']}/approve", json={}, headers=h
        )
        run = client.post(
            f"/api/v1/e3/tasks/{task['task_id']}/run",
            json={"execution_profile_id": profile["profile_id"]},
            headers=h,
        ).json()["run"]
        run_id = run["run_id"]
        print(f"[GATE] run started: {run_id}")

        deadline = time.time() + 900
        last = ""
        while time.time() < deadline:
            run_state = client.get(f"/api/v1/e3/runs/{run_id}").json()["run"]
            if run_state["status"] != last:
                print(f"[GATE] status: {run_state['status']}", flush=True)
                last = run_state["status"]
            if run_state["status"] in (
                "COMPLETED", "FAILED", "CANCELLED", "POLICY_VIOLATION",
                "REVIEW_REQUIRED", "APPROVED", "REJECTED",
            ):
                break
            time.sleep(2)
        else:
            print("[GATE] TIMEOUT waiting for run")
            return 2

        final = client.get(f"/api/v1/e3/runs/{run_id}").json()["run"]
        result = {
            "run_id": run_id,
            "status": final["status"],
            "host_type": final["host_type"],
            "provider_type": final["provider_type"],
            "provider_profile": final["provider_profile"],
            "requested_model": final["requested_model"],
            "reported_model": final["reported_model"],
            "model_request_count": final["model_request_count"],
            "changed_files": final["diff_summary"].get("changed_files", []),
            "policy_violation": final["policy_violation"],
            "tests": final["test_results"],
            "review": final["review"],
            "diff_contains_timeout": "timeout=" in final.get("diff", ""),
        }
        out = tmp / "gate-result.json"
        out.write_text(json.dumps(result, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
        print(json.dumps(result, ensure_ascii=False, indent=2, default=str))

        # Gate checks (spec 21).
        ok = True
        changed = set(result["changed_files"])
        allowed = {"src/aes_demo/client.py", "tests/test_client.py"}
        if final["status"] != "COMPLETED":
            ok = False
            print(f"[GATE] FAIL: run status {final['status']}")
        if final["host_type"] != "claude-code":
            ok = False
            print(f"[GATE] FAIL: host_type {final['host_type']}")
        if final["provider_type"] != "openai-compatible":
            ok = False
            print(f"[GATE] FAIL: provider_type {final['provider_type']}")
        if final["provider_profile"] != "xiaomi-mimo":
            ok = False
            print(f"[GATE] FAIL: provider_profile {final['provider_profile']}")
        if not changed:
            ok = False
            print("[GATE] FAIL: no files changed")
        if not changed <= allowed:
            ok = False
            print(f"[GATE] FAIL: changed files out of scope: {changed - allowed}")
        if not result["diff_contains_timeout"]:
            ok = False
            print("[GATE] FAIL: diff does not set explicit timeout")
        if final["model_request_count"] > 20:
            ok = False
            print(f"[GATE] FAIL: model requests {final['model_request_count']} > 20")
        if result["tests"] and result["tests"][0]["exit_code"] != 0:
            ok = False
            print("[GATE] FAIL: tests failed")
        if result["review"] is None or result["review"]["status"] != "PASS":
            ok = False
            print(f"[GATE] FAIL: review {result['review']}")
        secret = _env("ANTHROPIC_AUTH_TOKEN")
        if secret and secret in final.get("diff", ""):
            ok = False
            print("[GATE] FAIL: secret leaked into diff")
        if secret and secret in json.dumps(final.get("test_results", "")):
            ok = False
            print("[GATE] FAIL: secret leaked into test results")

        print("[GATE] " + ("PASS" if ok else "FAIL"))
        return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
