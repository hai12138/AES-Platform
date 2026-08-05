"""S13 Final Human Acceptance — drive the AES E4 frozen artifact.

Runs acceptance paths 1-6 against the packaged backend (real artifact) via its
HTTP API, records evidence, and dumps a state fingerprint used by the restart
persistence path (path 7). The UI-visible acceptance points (Deterministic
hidden in developer mode, secret masking, role clarity, planning-model gate)
are checked by a separate browser driver (msedge + Playwright).

Usage:
  python scripts/acceptance/run_s13_final_acceptance.py --base http://127.0.0.1:8444
"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

from s13_acceptance_client import ArtifactClient, wait_health, wait_run

REPO = Path(__file__).resolve().parents[2]
DEMO = REPO / "examples" / "aes-demo-project"
EVIDENCE: dict[str, object] = {}
STATE: dict[str, object] = {}

MOCK_PORT = 9451
# The bundled demo agent (generic_agent.py) creates ONLY
# src/aes_demo/client.py + tests/test_client.py, so the acceptance harness's
# fake planning model declares exactly that output (a test double, not a change
# to the product's acceptance rules).
MOCK_ARCHITECTURE = {
    "goal": "验收目标",
    "tech_stack": ["python", "fastapi", "jwt"],
    "modules": [{"name": "aes_demo", "purpose": "核心应用逻辑"}, {"name": "auth", "purpose": "认证"}],
    "directory_structure": ["src/aes_demo/client.py", "src/aes_demo/__init__.py", "tests/test_client.py"],
    "data_models": [{"name": "User", "fields": [{"name": "id", "type": "int", "description": "主键"}, {"name": "username", "type": "str", "description": "用户名"}]}],
    "api_design": [{"method": "GET", "path": "/health", "purpose": "健康检查"}, {"method": "POST", "path": "/auth/login", "purpose": "登录"}],
    "security_plan": ["JWT 令牌鉴权", "密码单向哈希"],
    "testing_plan": ["pytest 单元测试"],
    "deployment_plan": ["本地开发运行"],
    "implementation_steps": ["搭建骨架", "实现认证", "编写测试"],
    "risks": [{"risk": "认证设计", "mitigation": "批准前确认"}],
    "open_questions": ["是否需要角色权限？"],
    "milestones": ["骨架", "认证", "测试"],
    "acceptance_criteria": [
        "项目包含 src/aes_demo/client.py 文件",
        "自动化测试存在且测试命令退出码为 0",
    ],
}


class _MockHandler(BaseHTTPRequestHandler):
    def do_POST(self):  # noqa: N802
        length = int(self.headers.get("Content-Length", 0))
        self.rfile.read(length)
        body = json.dumps(
            {
                "id": "mock-req-1",
                "model": "mock-planning",
                "choices": [{"message": {"role": "assistant", "content": json.dumps(MOCK_ARCHITECTURE, ensure_ascii=False)}}],
                "usage": {"total_tokens": 1},
            }
        ).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):  # noqa: A003
        pass


def start_mock() -> HTTPServer:
    server = HTTPServer(("127.0.0.1", MOCK_PORT), _MockHandler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


def path1_model_services(client: ArtifactClient, out_dir: Path) -> dict[str, object]:
    """路径一：模型服务 — 两个 OpenAI-Compatible 连接 + 测试/列表/编辑/复制/禁用/启用/引用."""
    ev: dict[str, object] = {}
    base = f"http://127.0.0.1:{MOCK_PORT}/v1"

    c1 = client.create_connection({
        "name": "验收连接一", "provider_type": "openai-compatible", "profile_id": "custom-openai",
        "base_url": base, "model": "acceptance-model-a", "api_key": "secret-aaaa",
        "purpose": "any", "is_default": True,
    })["connection"]
    c2 = client.create_connection({
        "name": "验收连接二", "provider_type": "openai-compatible", "profile_id": "xiaomi-mimo",
        "base_url": base, "model": "acceptance-model-b", "api_key": "secret-bbbb",
        "purpose": "planning",
    })["connection"]
    ev["created_connections"] = [c1["name"], c2["name"]]
    ev["different_models"] = (c1["model"] != c2["model"])

    # Test (against the local mock -> success), persisted on the connection.
    r1 = client.test_connection(c1["connection_id"])["result"]
    r2 = client.test_connection(c2["connection_id"])["result"]
    ev["test_results"] = [r1.get("success"), r2.get("success")]
    ev["test_persisted"] = bool(client.get_connection(c1["connection_id"])["connection"]["last_test_result"])

    listed = client.list_connections()["connections"]
    ev["list_contains_both"] = {c["name"] for c in listed} >= {"验收连接一", "验收连接二"}
    ev["secret_masked_in_list"] = all(
        c["secret_ref"].startswith(("session:", "env:")) for c in listed
    )

    # Edit: rename + model change, WITHOUT re-supplying the key. The masked
    # secret reference must survive (never overwritten by the mask).
    patched = client.patch_connection(c1["connection_id"], {"name": "验收连接一改", "model": "acceptance-model-a2"})["connection"]
    ev["edit_kept_secret_ref"] = patched["secret_ref"].startswith("session:")
    ev["edit_applied"] = patched["name"] == "验收连接一改" and patched["model"] == "acceptance-model-a2"

    # Copy.
    clone = client.copy_connection(c1["connection_id"])["connection"]
    ev["copy_created"] = clone["name"] == "验收连接一改（副本）" and clone["connection_id"] != c1["connection_id"]

    # Disable then re-enable.
    disabled = client.set_connection_enabled(c2["connection_id"], False)["connection"]
    reenabled = client.set_connection_enabled(c2["connection_id"], True)["connection"]
    ev["disable_enable"] = (disabled["enabled"] is False) and (reenabled["enabled"] is True)

    # Execution-profile reference visibility.
    profile = client.create_profile({
        "name": "验收引用方案", "host_type": "command", "provider_connection_id": c2["connection_id"],
    })["profile"]
    refs = client.connection_references(c2["connection_id"])["execution_profiles"]
    ev["reference_profiles"] = [p["profile_id"] for p in refs]
    ev["reference_visible"] = profile["profile_id"] in ev["reference_profiles"]

    # Default marker.
    after_default = client.list_connections()["connections"]
    ev["single_default"] = sum(1 for c in after_default if c["is_default"]) == 1
    ev["default_is_c1"] = next(c for c in after_default if c["connection_id"] == c1["connection_id"])["is_default"]

    return ev


def path2_model_roles(client: ArtifactClient, profile_id: str) -> dict[str, object]:
    """路径二：模型角色 — 规划/审查/Coding Agent 三角色 + 控制模式 + 生效来源."""
    ev: dict[str, object] = {}
    catalog = client.catalog()
    groups = {g["key"]: g for g in catalog["groups"]}
    role_keys = {i["key"] for i in groups["model_provider"]["items"] if i["key"].startswith("role.")}
    ev["roles_in_catalog"] = sorted(role_keys)
    ev["has_three_roles"] = {"role.planning", "role.review", "role.coding"} <= role_keys
    zh = {g["key"]: g["zh_name"] for g in catalog["groups"]}
    ev["group_zh_names"] = {
        "agent_host": zh.get("agent_host"),
        "model_provider": zh.get("model_provider"),
        "execution_profile": zh.get("execution_profile"),
    }

    # Control-mode previews.
    host_managed = client.create_profile({"name": "验收Host管理", "host_type": "command"})["profile"]
    src = client.effective_source(host_managed["profile_id"])
    ev["host_managed_source"] = src["model_source"]
    ev["host_managed_mode_label"] = src["mode_label"]

    if profile_id:
        aes = client.effective_source(profile_id)
        ev["aes_managed_source"] = aes["model_source"]
        ev["aes_managed_mode_label"] = aes["mode_label"]
        ev["aes_managed_connection"] = aes["connection_name"]
        ev["aes_managed_model"] = aes["model"]
    return ev


def path3_architecture(client: ArtifactClient, planning_conn_id: str) -> dict[str, object]:
    """路径三：架构生成 + 无静默模板."""
    ev: dict[str, object] = {}
    # With a usable planning model -> source=model, real provider+model.
    proposal = client.project_generate("创建一个 FastAPI 登录项目")
    ev["model_source"] = proposal.get("source")
    ev["model_provider"] = proposal.get("provider_type")
    ev["model_connection"] = proposal.get("connection_id")
    ev["model_reason"] = proposal.get("reason")

    # Disable every planning-capable connection (purpose planning/any) — the
    # user action "禁用规划模型" taken fully — then regenerate. The system must
    # degrade to the template with an explicit reason, never silently.
    planning_capable = [
        c["connection_id"]
        for c in client.list_connections()["connections"]
        if c.get("purpose") in ("planning", "any")
    ]
    for cid in planning_capable:
        client.set_connection_enabled(cid, False)
    status = client.planning_status()
    ev["planning_unavailable"] = status.get("available") is False
    ev["failed_connections"] = status.get("failed_connections")
    again = client.project_generate("创建一个 FastAPI 登录项目")
    ev["template_source"] = again.get("source")
    ev["template_reason_mentions_planning"] = "AES 规划模型" in again.get("reason", "")
    ev["template_reason"] = again.get("reason")
    ev["planning_diagnosis_carried"] = (again.get("planning_diagnosis") or {}).get("available") is False
    # Re-enable the planning connection for the remaining paths.
    client.set_connection_enabled(planning_conn_id, True)
    return ev


def path4_demo_repair(client: ArtifactClient, out_dir: Path, profile_id: str) -> dict[str, object]:
    """路径四：示例项目修复 — Audit → 批量批准 → 修复任务 → Coding Agent → AES pytest → 独立 Review."""
    ev: dict[str, object] = {}
    demo = out_dir / "demo-copy"
    if demo.exists():
        shutil.rmtree(demo)
    shutil.copytree(DEMO, demo)
    project = client.import_project(str(demo))["project"]
    project_id = project["project_id"]
    ev["project_id"] = project_id

    audit = client.create_audit(project_id)["audit"]
    audit_id = audit["audit_id"]
    review = client.get_review(audit_id)["review"]
    actionable = [f for f in review["findings"] if f["requires_action"]]
    ev["audit_id"] = audit_id
    ev["actionable_findings"] = len(actionable)
    ev["finding_titles"] = [f["title"] for f in actionable]

    # Batch approve all actionable.
    if actionable:
        client.apply_review_batch(audit_id, "APPROVED", {"finding_ids": [f["finding_id"] for f in actionable]})
        draft = client.fix_task_draft(audit_id, [f["finding_id"] for f in actionable], profile_id)
        ev["draft_findings"] = len(draft.get("finding_ids", []))
        ev["draft_has_files"] = bool(draft.get("files_allowed"))
        ev["draft_has_acceptance"] = bool(draft.get("acceptance_criteria"))
        created = client.create_fix_task(audit_id, [f["finding_id"] for f in actionable], {
            "execution_profile_id": profile_id, "priority": "MEDIUM", "max_rounds": 3,
        })
        task_id = created["task"]["task_id"]
    else:
        task = client.create_task(project_id, "验收修复任务", "修复示例项目，为 HTTP 客户端设置显式超时。")
        task_id = task["task"]["task_id"]
    ev["task_id"] = task_id

    plan = client.generate_plan(task_id, profile_id)["plan"]
    client.approve_plan(task_id, plan["plan_id"])
    run = client.start_run(task_id, profile_id)["run"]
    finished = wait_run(client, run["run_id"], timeout=420)
    ev["run_status"] = finished.get("status")
    ev["reported_model"] = finished.get("reported_model")
    ev["control_mode"] = finished.get("provider_control_mode")

    tests = finished.get("test_results") or []
    ev["test_evidence_count"] = len(tests)
    if tests:
        primary = next((t for t in tests if t.get("kind") == "primary"), tests[0])
        ev["original_command"] = primary.get("command")
        ev["resolved_command"] = primary.get("resolved_command")
        ev["python_path"] = primary.get("python_path")
        ev["env_source"] = primary.get("env_source")
        ev["exit_code"] = primary.get("exit_code")
        ev["has_stdout"] = bool(primary.get("stdout") or primary.get("stderr"))
        ev["working_directory"] = primary.get("working_directory")
        # Packaged rule: never the AES product exe as the Python interpreter.
        import os
        exe_name = os.path.basename((primary.get("python_path") or "").replace("\\", "/")).lower()
        ev["python_not_product_exe"] = not exe_name.startswith("aes")
        ev["env_source_known"] = primary.get("env_source") in (
            "project-specified", "project-venv", "configured", "path-probe",
        )
    ev["review_present"] = bool(finished.get("review"))
    if finished.get("review"):
        ev["review_status"] = finished["review"].get("status")
        ev["review_checks"] = len(finished.get("review", {}).get("checks", []))
    ev["event_sources"] = sorted({e.get("source") for e in finished.get("events", [])})

    # User final approval -> COMPLETED.
    if finished.get("status") == "COMPLETED":
        client.decide(finished["run_id"], "APPROVED", "验收批准")
        ev["task_after_approval"] = client.get_task(task_id)["task"]["status"]
    return ev


def path5_review_bulk(client: ArtifactClient, audit_id: str) -> dict[str, object]:
    """路径五：Review 批量闭环 — 批量拒绝/按筛选批准/草案/幂等."""
    ev: dict[str, object] = {}
    review = client.get_review(audit_id)["review"]
    actionable = [f for f in review["findings"] if f["requires_action"]]
    ev["actionable"] = len(actionable)
    if not actionable:
        ev["skipped"] = "no actionable findings"
        return ev

    # Bulk reject all, then approve by severity filter.
    rej = client.apply_review_batch(audit_id, "REJECTED", {"finding_ids": [f["finding_id"] for f in actionable]})
    ev["bulk_reject_applied"] = len(rej.get("applied", []))
    top_severity = actionable[0]["severity"]
    appr = client.apply_review_batch(audit_id, "APPROVED", {"filter": {"severity": top_severity}})
    ev["filter_approve_severity"] = top_severity
    ev["filter_approve_applied"] = len(appr.get("applied", []))
    review = client.get_review(audit_id)["review"]
    ev["pending_after_filter"] = review.get("pending_review")

    # Draft from approved findings.
    approved = [f["finding_id"] for f in review["findings"]
                if f["requires_action"] and f["decision"] == "APPROVED"]
    if approved:
        draft = client.fix_task_draft(audit_id, approved)
        ev["draft_includes"] = {
            "findings": len(draft.get("finding_ids", [])),
            "evidence_fields": sorted(draft.get("findings", [{}])[0].keys()),
            "files": bool(draft.get("files_allowed")),
            "acceptance": bool(draft.get("acceptance_criteria")),
            "test_command": bool(draft.get("test_command")),
            "budget": bool(draft.get("budget")),
            "priority": bool(draft.get("priority")),
        }
        # Idempotency: two creates -> same task.
        first = client.create_fix_task(audit_id, approved, {"priority": "MEDIUM"})
        second = client.create_fix_task(audit_id, approved, {"priority": "MEDIUM"})
        ev["idempotent_same_task"] = (second.get("idempotent") is True) and (
            second["task"]["task_id"] == first["task"]["task_id"]
        )
        ev["first_task"] = first["task"]["task_id"]
    return ev


def path6_nl_project(client: ArtifactClient, out_dir: Path, profile_id: str) -> dict[str, object]:
    """路径六：自然语言创建项目 — 批准前不写业务代码；AES 只建工作区+控制元数据；业务代码由 Coding Agent 创建."""
    ev: dict[str, object] = {}
    ws = client.project_workspace()["workspace"]
    target = str(Path(ws) / "nl-acceptance-project")
    if Path(target).exists():
        shutil.rmtree(target)

    # Generate (planning disabled -> explicit template). Nothing written yet.
    proposal = client.project_generate("创建一个 FastAPI 登录项目")
    ev["generated_source"] = proposal.get("source")
    ev["pre_approval_target_absent"] = not Path(target).exists()

    created = client.project_create(
        "创建一个 FastAPI 登录项目", proposal["architecture"], target,
        {"execution_profile_id": profile_id},
    )
    ev["project_id"] = created["project"]["project_id"]
    ev["task_id"] = created["task"]["task_id"]

    control = Path(target) / ".aes" / "project.json"
    ev["control_metadata_exists"] = control.exists()
    business = [p for p in Path(target).iterdir() if p.name not in (".aes", ".git")]
    ev["business_files_after_create"] = [p.name for p in business]
    ev["aes_only_writes_control"] = business == [] and control.exists()

    # Run the controlled task: Coding Agent creates business code under supervision.
    plan = client.generate_plan(created["task"]["task_id"], profile_id)["plan"]
    client.approve_plan(created["task"]["task_id"], plan["plan_id"])
    run = client.start_run(created["task"]["task_id"], profile_id)["run"]
    finished = wait_run(client, run["run_id"], timeout=420)
    ev["nl_run_status"] = finished.get("status")
    after = sorted(p.name for p in Path(target).iterdir() if p.name not in (".aes", ".git"))
    ev["business_files_after_run"] = after
    ev["agent_created_business_code"] = len(after) > 0
    return ev


def snapshot_state(client: ArtifactClient) -> dict[str, object]:
    """Comprehensive state fingerprint for the restart-persistence path:
    connections + default + profiles + references + tasks + run test evidence +
    review + finding-to-task links."""
    projects = [p["project_id"] for p in client.list_projects()["projects"]]
    tasks: list[dict[str, object]] = []
    for project_id in projects:
        for t in client.get(f"/e3/tasks?project_id={project_id}")["tasks"]:
            task = client.get_task(t["task_id"])["task"]
            runs = []
            for r in task.get("runs") or []:
                full = client.get_run(r["run_id"])["run"]
                runs.append({
                    "run_id": r["run_id"], "status": full.get("status"),
                    "test_results": [
                        {
                            "command": tr.get("command"), "resolved_command": tr.get("resolved_command"),
                            "python_path": tr.get("python_path"), "env_source": tr.get("env_source"),
                            "exit_code": tr.get("exit_code"),
                        }
                        for tr in full.get("test_results") or []
                    ],
                    "review": (full.get("review") or {}).get("status"),
                    "event_sources": sorted({e.get("source") for e in full.get("events", [])}),
                })
            tasks.append({"task_id": task["task_id"], "status": task["status"], "runs": runs})
    audits = client.list_audits()["audits"]
    finding_links: list[dict[str, object]] = []
    for a in audits:
        review = client.get_review(a["audit_id"])["review"]
        finding_links.append({
            "audit_id": a["audit_id"],
            "findings_with_task": [
                {"finding_id": f["finding_id"], "task_id": f.get("task_id"), "status": f.get("fix_task_status")}
                for f in review["findings"] if f.get("task_id")
            ],
        })
    return {
        "connections": client.list_connections()["connections"],
        "profiles": client.list_profiles()["profiles"],
        "projects": projects,
        "tasks": tasks,
        "finding_links": finding_links,
        "planning_status": client.planning_status(),
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base", default="http://127.0.0.1:8444")
    parser.add_argument("--out", default=str(REPO / ".acceptance-e4"))
    args = parser.parse_args()

    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    wait_health(args.base)
    client = ArtifactClient(args.base)
    client.bootstrap()
    client.setup()
    client.dismiss_onboarding()
    # A local mock serves the OpenAI-compatible endpoints for the two model
    # connections and the planning model (offline acceptance, no paid calls).
    mock = start_mock()
    try:
        return _run(client, out_dir)
    finally:
        mock.shutdown()


def _run(client: ArtifactClient, out_dir: Path) -> int:
    # ---- path 1: model services ----
    EVIDENCE["path1_model_services"] = path1_model_services(client, out_dir)

    # ---- path 2: model roles (needs a profile pinned to a connection) ----
    conns = client.list_connections()["connections"]
    planning_conn = next((c for c in conns if c["purpose"] == "planning"), conns[0])
    aes_profile = client.create_profile({
        "name": "验收AES管理方案", "host_type": "command",
        "provider_connection_id": planning_conn["connection_id"],
    })["profile"]
    EVIDENCE["path2_model_roles"] = path2_model_roles(client, aes_profile["profile_id"])

    # ---- path 3: architecture + no silent template ----
    EVIDENCE["path3_architecture"] = path3_architecture(client, planning_conn["connection_id"])

    # ---- path 4: demo repair ----
    EVIDENCE["path4_demo_repair"] = path4_demo_repair(client, out_dir, aes_profile["profile_id"])

    # ---- path 5: review bulk (reuse the demo audit) ----
    audits = client.list_audits()["audits"]
    if audits:
        EVIDENCE["path5_review_bulk"] = path5_review_bulk(client, audits[0]["audit_id"])

    # ---- path 6: NL project flow ----
    EVIDENCE["path6_nl_project"] = path6_nl_project(client, out_dir, aes_profile["profile_id"])

    # ---- state fingerprint for restart persistence (path 7) ----
    STATE.update(snapshot_state(client))
    (out_dir / "evidence.json").write_text(
        json.dumps(EVIDENCE, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    (out_dir / "state-before-restart.json").write_text(
        json.dumps(STATE, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(json.dumps(EVIDENCE, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    raise SystemExit(main())
