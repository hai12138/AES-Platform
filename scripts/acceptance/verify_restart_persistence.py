"""Path 7: restart persistence — compare the pre-restart state fingerprint to
the restarted artifact's live state.

Usage:
  python scripts/acceptance/verify_restart_persistence.py --base http://127.0.0.1:8444
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from s13_acceptance_client import ArtifactClient, wait_health

REPO = Path(__file__).resolve().parents[2]


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base", default="http://127.0.0.1:8444")
    parser.add_argument("--state", default=str(REPO / ".acceptance-e4" / "state-before-restart.json"))
    args = parser.parse_args()

    before = json.loads(Path(args.state).read_text(encoding="utf-8"))
    wait_health(args.base)
    client = ArtifactClient(args.base)
    client.bootstrap()

    checks: dict[str, object] = {}

    # Connections: ids, names, models, default, enabled, purpose, masked secret.
    before_conns = {c["connection_id"]: c for c in before["connections"]}
    after_conns = {c["connection_id"]: c for c in client.list_connections()["connections"]}
    checks["connections_preserved"] = set(before_conns) == set(after_conns)
    checks["connection_details_preserved"] = all(
        after_conns[cid]["name"] == c["name"]
        and after_conns[cid]["model"] == c["model"]
        and after_conns[cid]["enabled"] == c["enabled"]
        and after_conns[cid]["is_default"] == c["is_default"]
        and after_conns[cid]["purpose"] == c["purpose"]
        and after_conns[cid]["secret_ref"].startswith(("session:", "env:"))
        for cid, c in before_conns.items()
        if cid in after_conns
    )

    # Execution profiles (including connection references).
    before_profiles = {p["profile_id"]: p for p in before["profiles"]}
    after_profiles = {p["profile_id"]: p for p in client.list_profiles()["profiles"]}
    checks["profiles_preserved"] = set(before_profiles) == set(after_profiles)
    checks["profile_references_preserved"] = all(
        after_profiles[pid]["provider_connection_id"] == p.get("provider_connection_id", "")
        for pid, p in before_profiles.items()
        if pid in after_profiles
    )

    # Projects.
    before_projects = set(before.get("projects", []))
    after_projects = {p["project_id"] for p in client.list_projects()["projects"]}
    checks["projects_preserved"] = before_projects <= after_projects

    # Tasks + run test evidence + review + event sources.
    def _tasks_map(client_: ArtifactClient):
        """Fetch FULL run detail (test evidence + review + events) so the
        comparison is apples-to-apples with the pre-restart snapshot."""
        out: dict[str, dict] = {}
        for project_id in after_projects:
            for t in client_.get(f"/e3/tasks?project_id={project_id}")["tasks"]:
                task = client_.get_task(t["task_id"])["task"]
                full_runs = []
                for r in task.get("runs") or []:
                    full = client_.get_run(r["run_id"])["run"]
                    full_runs.append({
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
                task = {**task, "runs": full_runs}
                out[t["task_id"]] = task
        return out

    after_tasks = _tasks_map(client)
    before_tasks = {t["task_id"]: t for t in before.get("tasks", [])}
    checks["tasks_preserved"] = set(before_tasks) <= set(after_tasks)
    evidence_ok = True
    for tid, t in before_tasks.items():
        if tid not in after_tasks:
            evidence_ok = False
            break
        before_runs = {r["run_id"]: r for r in t["runs"]}
        after_runs = {r["run_id"]: r for r in (after_tasks[tid].get("runs") or [])}
        for rid, br in before_runs.items():
            ar = after_runs.get(rid)
            if ar is None:
                evidence_ok = False
                break
            if br.get("review") != ar.get("review"):
                evidence_ok = False
                break
            for btr, atr in zip(br.get("test_results", []), ar.get("test_results", [])):
                if (btr.get("resolved_command"), btr.get("python_path"),
                        btr.get("env_source"), btr.get("exit_code")) != (
                        atr.get("resolved_command"), atr.get("python_path"),
                        atr.get("env_source"), atr.get("exit_code")):
                    evidence_ok = False
                    break
    checks["test_evidence_review_preserved"] = evidence_ok

    # Finding -> repair-task links.
    before_links = {l["audit_id"]: l for l in before.get("finding_links", [])}
    after_links = {}
    for a in client.list_audits()["audits"]:
        review = client.get_review(a["audit_id"])["review"]
        after_links[a["audit_id"]] = [
            {"finding_id": f["finding_id"], "task_id": f.get("task_id")}
            for f in review["findings"] if f.get("task_id")
        ]
    # Normalize both sides to {finding_id, task_id} (the pre-restart snapshot
    # carried an extra status key).
    checks["finding_task_links_preserved"] = all(
        [{"finding_id": x["finding_id"], "task_id": x["task_id"]}
         for x in before_links[a]["findings_with_task"]]
        == after_links.get(a, [])
        for a in before_links
    )

    print(json.dumps(checks, ensure_ascii=False, indent=2))
    ok = all(checks.values())
    return 0 if ok else 1


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    raise SystemExit(main())
