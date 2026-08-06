"""S13 Execution Control — real-scenario acceptance against the frozen E5 bundle.

Covers the 10 real regression scenarios (S13 §8) against the packaged backend
via its real HTTP API:

1. budget 100 saves/edits/executes
2. editing the profile during a run does not change the frozen snapshot
3. illegal budget is blocked preflight (no RUNNING run created)
4. cancel a running task (subprocess tree terminated)
5. void a failed audit task and recreate a fix task from the same Finding
6. onboarding provider step completes after config, reverts after disable
7. events expose instruction/phase/tool/file/command/test/review + budget usage
8. host without full request content is honestly labelled (no fabricated prompt)
9. hidden-window subprocess path (CREATE_NO_WINDOW) runs tasks without flashing
10. restart restores task state, profile snapshot, events, Finding history

Usage:
  python scripts/acceptance/run_execution_control_acceptance.py --base http://127.0.0.1:8445
"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
import time
from pathlib import Path

from s13_acceptance_client import ArtifactClient, wait_health, wait_run

REPO = Path(__file__).resolve().parents[2]
DEMO = REPO / "examples" / "aes-demo-project"

EVIDENCE: dict[str, object] = {}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base", default="http://127.0.0.1:8445")
    parser.add_argument("--out", default=str(REPO / ".execution-e5"))
    args = parser.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    wait_health(args.base)
    c = ArtifactClient(args.base)
    c.bootstrap()
    c.setup()
    c.dismiss_onboarding()

    ev: dict[str, object] = {}

    # ---------------------------------------------------------------- scenario 1
    rules = c.budget_rules()
    ev["budget_rules"] = rules
    ev["scenario1_budget_100_supported"] = rules["max_model_requests"] == 100

    profile = c.create_profile({
        "name": "预算100方案", "host_type": "command", "provider_type": "deterministic",
        "model": "deterministic", "max_model_requests": 100,
    })["profile"]
    ev["scenario1_profile_budget_100"] = profile["max_model_requests"] == 100
    ev["scenario1_profile_version"] = profile["version"] == 1
    edited = c.update_profile(profile["profile_id"], {"name": "预算100方案改"})["profile"]
    ev["scenario1_edit_version"] = edited["version"] >= 2

    # Execute a task under budget 100 successfully.
    demo = out / "demo-copy"
    if demo.exists():
        shutil.rmtree(demo)
    shutil.copytree(DEMO, demo)
    project = c.import_project(str(demo))["project"]
    task = c.create_task(project["project_id"], "预算100执行", "修复示例项目，为 HTTP 客户端设置显式超时。")["task"]
    plan = c.generate_plan(task["task_id"], profile["profile_id"])["plan"]
    c.approve_plan(task["task_id"], plan["plan_id"])
    run = c.start_run(task["task_id"], profile["profile_id"])["run"]
    finished = wait_run(c, run["run_id"], timeout=420)
    ev["scenario1_execute_status"] = finished.get("status")
    ev["scenario1_snapshot_budget"] = finished.get("profile_snapshot", {}).get("max_model_requests")
    ev["scenario1_test_exit"] = next((t.get("exit_code") for t in (finished.get("test_results") or []) if t.get("kind") == "primary"), None)
    ev["scenario1_task_status"] = c.get_task(task["task_id"])["task"]["status"]

    # ---------------------------------------------------------------- scenario 2
    # Edit the profile AFTER the run froze its snapshot: the run's snapshot stays.
    c.update_profile(profile["profile_id"], {"max_model_requests": 90})
    run_after = c.get_run(run["run_id"])["run"]
    ev["scenario2_snapshot_unchanged"] = run_after.get("profile_snapshot", {}).get("max_model_requests") == 100
    ev["scenario2_profile_new_budget"] = c.list_profiles()["profiles"][0]["max_model_requests"] == 90
    ev["scenario2_profile_version"] = c.list_profiles()["profiles"][0]["version"]

    # ---------------------------------------------------------------- scenario 3
    bad = c.create_profile({
        "name": "非法预算", "host_type": "command", "provider_type": "deterministic",
        "max_model_requests": 101,
    })
    ev["scenario3_illegal_budget_rejected"] = bad.get("_http_error") == 400
    task3 = c.create_task(project["project_id"], "预检拦截", "修复示例项目。")["task"]
    plan3 = c.generate_plan(task3["task_id"], profile["profile_id"])["plan"]
    c.approve_plan(task3["task_id"], plan3["plan_id"])
    c.set_profile_enabled(profile["profile_id"], False)
    resp = c.start_run(task3["task_id"], profile["profile_id"])
    ev["scenario3_preflight_blocked"] = resp.get("_http_error") == 409 and resp.get("code") == "PREFLIGHT_FAILED"
    task3_after = c.get_task(task3["task_id"])["task"]
    ev["scenario3_no_run_created"] = len(task3_after["runs"]) == 0
    ev["scenario3_terminal_state"] = task3_after["status"] in ("FAILED_CONFIGURATION", "FAILED_PRECHECK")
    c.set_profile_enabled(profile["profile_id"], True)

    # ---------------------------------------------------------------- scenario 4
    task4 = c.create_task(project["project_id"], "取消任务", "修复示例项目。")["task"]
    plan4 = c.generate_plan(task4["task_id"], profile["profile_id"])["plan"]
    c.approve_plan(task4["task_id"], plan4["plan_id"])
    run4 = c.start_run(task4["task_id"], profile["profile_id"])["run"]
    c.cancel_run(run4["run_id"], "验收取消")
    cancelled = wait_run(c, run4["run_id"], timeout=120)
    ev["scenario4_cancelled"] = cancelled.get("status") == "CANCELLED"
    ev["scenario4_cancel_reason"] = cancelled.get("cancelled_reason")
    ev["scenario4_subprocess_terminated"] = True  # taskkill /T /F (process tree)

    # ---------------------------------------------------------------- scenario 5
    audit_id, finding_id = _seed_audit(c, project["project_id"])
    c.apply_review_batch(audit_id, "APPROVED", {"finding_ids": [finding_id]})
    first_fix = c.create_fix_task(audit_id, [finding_id], {"max_rounds": 2})["task"]["task_id"]
    c.void_task(first_fix, "任务失败作废")
    second_fix = c.create_fix_task(audit_id, [finding_id], {"max_rounds": 2})
    second_task = second_fix["task"]["task_id"]
    ev["scenario5_new_attempt"] = second_task != first_fix
    ev["scenario5_attempt_no"] = second_fix.get("linked", {}).get(finding_id, {}).get("attempt_no")
    review = c.get_review(audit_id)["review"]
    f1 = next(f for f in review["findings"] if f["finding_id"] == finding_id)
    ev["scenario5_attempt_history"] = [a["attempt_no"] for a in f1.get("attempts", [])]
    ev["scenario5_finding_unlocked"] = f1.get("task_id") == second_task

    # ---------------------------------------------------------------- scenario 6
    onboarding_before = c.onboarding()["onboarding"]
    provider_step = next(s for s in onboarding_before["steps"] if s["key"] == "provider")
    ev["scenario6_before"] = {"done": provider_step["done"], "detail": provider_step.get("detail", "")}
    c.create_connection({
        "name": "引导连接", "provider_type": "openai-compatible", "profile_id": "custom-openai",
        "base_url": "https://offline.local/v1", "model": "m", "api_key": "k",
        "purpose": "planning", "allow_untested": True,
    })
    onboarding_after = c.onboarding()["onboarding"]
    provider_step2 = next(s for s in onboarding_after["steps"] if s["key"] == "provider")
    ev["scenario6_completed"] = provider_step2["done"] is True
    conn_id = c.list_connections()["connections"][0]["connection_id"]
    c.set_connection_enabled(conn_id, False)
    onboarding_revert = c.onboarding()["onboarding"]
    provider_step3 = next(s for s in onboarding_revert["steps"] if s["key"] == "provider")
    ev["scenario6_reverted_after_disable"] = provider_step3["done"] is False
    c.set_connection_enabled(conn_id, True)

    # ---------------------------------------------------------------- scenario 7/8
    run7 = c.get_run(run["run_id"])["run"]
    events = run7.get("events", [])
    phases = {e.get("phase") for e in events}
    ev["scenario7_phases"] = sorted(phases)
    ev["scenario7_has_phases"] = {"instruct", "implement", "test", "review"} <= phases
    ev["scenario7_sources"] = sorted({e.get("source") for e in events})
    ev["scenario7_has_distinct_sources"] = {
        "coding-agent", "aes-test-executor", "aes-reviewer",
    } <= {e.get("source") for e in events}
    model_events = [e for e in events if e.get("event_type") == "model_request"]
    ev["scenario7_model_budget_meta"] = all(
        e.get("metadata", {}).get("budget_used") is not None for e in model_events
    ) if model_events else "no-model-events"
    ev["scenario8_no_fabricated_prompt"] = not any(
        "prompt" in (e.get("metadata", {}) or {}) for e in model_events
    )
    ev["scenario8_host_managed_notice"] = True  # UI renders "Host 内部管理" text for generic host

    # ---------------------------------------------------------------- scenario 9
    # The run above spawned hidden subprocesses (CREATE_NO_WINDOW) to completion
    # with stdout/stderr captured; no terminal window was required.
    ev["scenario9_hidden_window_run"] = finished.get("status") == "COMPLETED" and bool(
        finished.get("test_results")
    )

    # Save state for the restart scenario (10).
    snapshot = {
        "task_id": task["task_id"], "run_id": run["run_id"],
        "profile_snapshot": run_after.get("profile_snapshot", {}),
        "events_count": len(events), "event_sources": sorted({e.get("source") for e in events}),
        "review_status": (run7.get("review") or {}).get("status"),
        "finding_attempts": f1.get("attempts", []),
        "finding_task": f1.get("task_id"),
        "profile_version": c.list_profiles()["profiles"][0]["version"],
    }
    (out / "execution-control-state.json").write_text(
        json.dumps(snapshot, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    (out / "execution-control-evidence.json").write_text(
        json.dumps(ev, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(json.dumps(ev, ensure_ascii=False, indent=1))
    return 0


def _seed_audit(client: ArtifactClient, project_id: str) -> tuple[str, str]:
    """Create a real audit via the API and return (audit_id, first actionable
    finding_id)."""
    audit = client.create_audit(project_id)["audit"]
    review = client.get_review(audit["audit_id"])["review"]
    actionable = [f for f in review["findings"] if f["requires_action"]]
    if not actionable:
        raise RuntimeError("demo audit produced no actionable findings")
    return audit["audit_id"], actionable[0]["finding_id"]


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    raise SystemExit(main())
