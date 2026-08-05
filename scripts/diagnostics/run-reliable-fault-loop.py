"""S13 Reliable Delivery — Run B only: real test-failure repair loop.

Reuses a completed golden-path install (Run A already reached COMPLETED) and
exercises the controlled-fault repair loop on an isolated copy:

    copy completed project -> inject ONE real fault (login returns
    access_token instead of token) -> AES runs pytest and records the failure
    (command / exit code / log) -> dispatch repair task (real Coding Agent,
    inheriting scope + failure evidence + budget) -> Coding Agent repairs ->
    AES re-runs pytest -> Reviewer re-reviews -> all pass -> WAITING_APPROVAL.

Usage: run-reliable-fault-loop.py <gp-install-root>
e.g.   run-reliable-fault-loop.py D:/product/AES-Platform/.reliable-gp5
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

_GP_MODULE = Path(__file__).resolve().parent / "run-reliable-delivery-golden-path.py"
_spec = importlib.util.spec_from_file_location("run_reliable_delivery_golden_path", _GP_MODULE)
_gp = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_gp)  # type: ignore[union-attr]

_Runner = _gp._Runner
_copy_project = _gp._copy_project
_inject_fault = _gp._inject_fault
_run_pytest = _gp._run_pytest
_dump = _gp._dump


def main() -> int:
    if len(sys.argv) < 2:
        print("usage: run-reliable-fault-loop.py <gp-install-root>")
        return 2
    root = Path(sys.argv[1])
    runner = _Runner(root)  # reopens the existing install / DB / workspace
    runner._profile_id = runner.configure()

    src = runner.services.dirs.workspace / "fastapi-auth-reliable"
    if not (src / "src" / "app").exists():
        print(f"completed project not found: {src}")
        return 2
    fault_dir = runner.services.dirs.workspace / "fastapi-auth-fault"
    if fault_dir.exists():
        import shutil

        shutil.rmtree(fault_dir)
    _copy_project(src, fault_dir)
    ok, fault_note = _inject_fault(fault_dir)
    if not ok:
        print(f"[fault] injection failed: {fault_note}")
        return 2
    pre = _run_pytest(fault_dir)
    runner._pre_failure = {
        "command": pre["command"],
        "exit_code": pre["exit_code"],
        "log_tail": (pre["stdout"] or pre["stderr"] or "")[-1200:],
    }
    print(f"[fault] injected: {fault_note}; AES pytest exit={pre['exit_code']}")
    if pre["exit_code"] == 0:
        print("[fault] ERROR: injected fault did NOT break pytest — aborting")
        return 3

    summary = runner.fault_task(fault_dir, fault_note)
    _dump(runner.out / "fault-repair-summary.json", summary)
    status = summary["task_status"]
    print(f"\n[fault] repair task final={status}")
    if status in ("WAITING_APPROVAL", "COMPLETED"):
        runner.final_approve(summary, "fault")
        print("[fault] repair COMPLETED after user final approval")
        return 0
    print(f"[fault] repair did NOT reach WAITING_APPROVAL — final={status}")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
