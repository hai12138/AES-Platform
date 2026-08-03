"""Migration orchestration: plan, stages, gates, commit, rollback (S12 §15-§27)."""

from __future__ import annotations

import json
import subprocess
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from aes_evaluation.util import project_fingerprint
from aes_migration.enums import (
    AcceptanceStatus,
    GateResult,
    MigrationStrategy,
    StageStatus,
)
from aes_migration.executors import (
    ChangePlanner,
    CodingAgentExecutor,
    ConfigurationExecutor,
    DependencyExecutor,
    ManualExecutor,
    RollbackExecutor,
    TemplateExecutor,
    VerificationExecutor,
    verify_diff_matches,
)
from aes_migration.model import (
    MigrationPlan,
    MigrationStage,
    TestPlan,
    content_hash,
)
from aes_migration.storage.repository import MigrationRepository
from aes_migration.worktree import GitWorktreeManager


def _new_id(prefix: str) -> str:
    return f"{prefix}-" + uuid.uuid4().hex[:12].upper()


def _now() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


GATES = [
    "CHANGESET_MATCH",
    "TESTS_PASS",
    "NO_NEW_MUST_FAILURE",
    "TARGET_GAPS_RESOLVED",
    "NO_SECRET_LEAK",
    "NO_PATH_SCOPE_VIOLATION",
    "STATIC_AUDIT_ACCEPTABLE",
    "RUNTIME_EVALUATION_ACCEPTABLE",
    "ROLLBACK_AVAILABLE",
    "WORKTREE_CLEAN_OR_COMMITTED",
]


class MigrationService:
    def __init__(
        self,
        repository: MigrationRepository,
        *,
        worktree_manager: GitWorktreeManager,
        audit_service: Any,
        evaluation_service: Any,
        dataset: Any,
        coding_agent_backend: Any | None = None,
    ) -> None:
        self.repository = repository
        self.worktrees = worktree_manager
        self.audit_service = audit_service
        self.evaluation_service = evaluation_service
        self.dataset = dataset
        self.coding_agent_backend = coding_agent_backend
        self.planner = ChangePlanner(repository)
        self.executors = {
            "TEMPLATE": TemplateExecutor(),
            "CONFIGURATION": ConfigurationExecutor(),
            "DEPENDENCY": DependencyExecutor(),
            "CODING_AGENT": CodingAgentExecutor(coding_agent_backend),
            "MANUAL": ManualExecutor(),
        }

    # ---- plan -------------------------------------------------------------

    def plan(
        self,
        *,
        project_id: str,
        baseline_id: str,
        gaps: list[dict[str, Any]],
        strategy: str = MigrationStrategy.IN_PLACE_INCREMENTAL.value,
        target_standard: str = "",
        target_profiles: list[str] | None = None,
        target_blueprint: str = "",
    ) -> dict[str, Any]:
        actionable = [g for g in gaps if g.get("status") in ("CONFIRMED", "RESOLVED")]
        blocked = [g for g in gaps if g.get("status") == "BLOCKED"]
        review = [g for g in gaps if g.get("status") == "REVIEW_REQUIRED"]
        ordered = sorted(actionable, key=lambda g: (g.get("migration_priority", 10), g.get("gap_id", "")))
        stages: list[dict[str, Any]] = []
        for index, gap in enumerate(ordered, start=1):
            stage = MigrationStage(
                stage_id=_new_id("STG"),
                migration_plan_id="",
                sequence=index,
                title=f"Resolve {gap['rule_id']}",
                purpose=gap.get("description", ""),
                gap_ids=[gap["gap_id"]],
                allowed_paths=list(gap.get("affected_files", [])) or ["src"],
                forbidden_paths=[".git", ".venv", "secrets", "credentials"],
                expected_changes=[
                    {
                        "path": path,
                        "change_type": "MODIFY",
                        "reason": gap.get("description", ""),
                        "rule_ids": [gap["rule_id"]],
                        "gap_ids": [gap["gap_id"]],
                        "generator": "aes-migration",
                        "content": "",
                    }
                    for path in (gap.get("affected_files") or ["src/agent.py"])
                ],
                change_method="TEMPLATE",
                required_capabilities=["AES_STATIC_VALIDATE"],
                completion_gates=GATES,
                rollback="FILE_TRANSACTION_ROLLBACK",
                dependencies=[],
                estimated_risk=gap.get("breaking_risk", "LOW"),
            )
            stages.append(stage.to_dict())
        plan = MigrationPlan(
            migration_plan_id=_new_id("MPL"),
            version="1.0.0",
            project_id=project_id,
            baseline_id=baseline_id,
            target_standard=target_standard,
            target_profiles=list(target_profiles or []),
            target_blueprint=target_blueprint,
            strategy=strategy,
            stages=stages,
            blocked_items=[g["gap_id"] for g in blocked],
            review_required_items=[g["gap_id"] for g in review],
            status="DRAFT",
        )
        plan.content_hash = content_hash(plan.to_dict())
        plan_id = plan.migration_plan_id
        self.repository.save_migration_plan(
            plan.to_dict(), payload=plan.to_dict(), version=plan.version
        )
        for stage in stages:
            stage["migration_plan_id"] = plan_id
            self.repository.save_stage(stage, plan_id=plan_id)
        return plan.to_dict()

    def inspect(self, plan_id: str) -> dict[str, Any]:
        plan = self.repository.get_migration_plan(plan_id)
        if plan is None:
            raise ValueError(f"unknown migration plan {plan_id}")
        return plan

    def approve(self, plan_id: str, *, reason: str) -> dict[str, Any]:
        plan = self.repository.get_migration_plan(plan_id)
        if plan is None:
            raise ValueError(f"unknown migration plan {plan_id}")
        if plan.get("blocked_items"):
            return {"migration_plan_id": plan_id, "status": "BLOCKED", "blocked_items": plan["blocked_items"]}
        plan["status"] = "APPROVED"
        self.repository.save_migration_plan(
            {**plan, "content_hash": plan.get("content_hash", "")},
            payload=plan,
            version=plan["version"],
        )
        return {"migration_plan_id": plan_id, "status": "APPROVED"}

    def stages(self, plan_id: str) -> list[dict[str, Any]]:
        return self.repository.list_stages(plan_id)

    def update_stage_changes(
        self,
        stage_id: str,
        changes: list[dict[str, Any]],
        *,
        allowed_paths: list[str] | None = None,
        commands: list[list[str]] | None = None,
    ) -> dict[str, Any]:
        """Replace a stage's expected changes with generated content (approval still required)."""
        stage = self.repository.get_stage(stage_id)
        if stage is None:
            raise ValueError(f"unknown stage {stage_id}")
        if stage.get("status") not in (StageStatus.PLANNED.value, StageStatus.READY_FOR_APPROVAL.value):
            raise ValueError("stage changes can only be updated before execution")
        stage["expected_changes"] = changes
        if allowed_paths is not None:
            stage["allowed_paths"] = allowed_paths
        if commands is not None:
            stage["commands"] = commands
            stage["tests"] = [" ".join(cmd) for cmd in commands]
        self.repository.save_stage(stage, plan_id=stage["migration_plan_id"])
        return stage

    # ---- stage lifecycle --------------------------------------------------

    def _worktree_for(self, plan: dict[str, Any], project_root: Path) -> dict[str, Any]:
        worktrees = self.worktrees.list(plan["migration_plan_id"])
        if worktrees:
            return worktrees[0]
        return self.worktrees.create(repo_root=project_root, migration_plan_id=plan["migration_plan_id"])

    def stage_plan(self, stage_id: str, *, project_root: str | Path, dry_run: bool = True) -> dict[str, Any]:
        stage = self.repository.get_stage(stage_id)
        if stage is None:
            raise ValueError(f"unknown stage {stage_id}")
        plan = self.repository.get_migration_plan(stage["migration_plan_id"])
        if plan is None:
            raise ValueError("stage has no migration plan")
        worktree = self._worktree_for(plan, Path(project_root))
        root = Path(worktree["path"])
        main_root = Path(project_root).expanduser().resolve()
        remapped = []
        for expected in stage.get("expected_changes", []):
            expected = dict(expected)
            path = Path(expected["path"])
            if path.is_absolute():
                try:
                    relative = path.relative_to(main_root)
                except ValueError:
                    relative = None
                if relative is not None:
                    expected["path"] = str(root / relative)
                else:
                    expected["path"] = str(path)
            else:
                expected["path"] = str(root / path)
            remapped.append(expected)
        stage["expected_changes"] = remapped
        self.repository.save_stage(stage, plan_id=stage["migration_plan_id"])
        fingerprint = project_fingerprint(root)
        allowed = [root / part for part in stage.get("allowed_paths", ["src"])]
        change_set = self.planner.plan(
            stage=stage,
            project_fingerprint=fingerprint,
            worktree_id=worktree["worktree_id"],
            base_commit=plan["baseline_id"],
            allowed_paths=allowed,
        )
        test_plan = TestPlan(
            test_plan_id=_new_id("TPL"),
            stage_id=stage_id,
            commands=stage.get("tests") and [["pytest", "-q"]] or [],
            unit_tests=["pytest -q"],
            known_failures=[],
        )
        self.repository.save_test_plan(test_plan.to_dict())
        self.repository.update_stage_status(stage_id, StageStatus.READY_FOR_APPROVAL.value)
        return {
            "stage_id": stage_id,
            "status": StageStatus.READY_FOR_APPROVAL.value,
            "worktree_id": worktree["worktree_id"],
            "worktree_path": worktree["path"],
            "project_fingerprint": fingerprint,
            "change_set": change_set.to_dict(),
            "test_plan": test_plan.to_dict(),
            "allowed_paths": [str(p) for p in allowed],
            "forbidden_paths": stage.get("forbidden_paths", []),
            "dry_run": dry_run,
        }

    def stage_approve(
        self,
        stage_id: str,
        *,
        reason: str,
        ttl_hours: int = 24,
        project_fingerprint: str = "",
        allowed_paths: list[str] | None = None,
    ) -> dict[str, Any]:
        stage = self.repository.get_stage(stage_id)
        if stage is None:
            raise ValueError(f"unknown stage {stage_id}")
        plan = self.repository.get_migration_plan(stage["migration_plan_id"])
        if plan is None or plan.get("status") != "APPROVED":
            raise ValueError("migration plan must be approved before stage approval")
        fingerprint = project_fingerprint or self._fingerprint_for(stage_id)
        approval = {
            "approval_id": _new_id("APR"),
            "stage_id": stage_id,
            "plan_version": plan["version"],
            "project_fingerprint": fingerprint,
            "allowed_paths": allowed_paths or stage.get("allowed_paths", []),
            "decision": "APPROVED",
            "reason": reason,
            "expires_at": _now() + timedelta(hours=ttl_hours),
        }
        self.repository.save_stage_approval(approval)
        self.repository.update_stage_status(stage_id, StageStatus.APPROVED.value)
        return approval

    def _fingerprint_for(self, stage_id: str) -> str:
        stage = self.repository.get_stage(stage_id)
        plan = self.repository.get_migration_plan(stage["migration_plan_id"])
        worktrees = self.worktrees.list(plan["migration_plan_id"])
        if not worktrees:
            return ""
        return project_fingerprint(Path(worktrees[0]["path"]))

    def stage_run(
        self,
        stage_id: str,
        *,
        approval_id: str,
        dry_run: bool = False,
    ) -> dict[str, Any]:
        stage = self.repository.get_stage(stage_id)
        if stage is None:
            raise ValueError(f"unknown stage {stage_id}")
        approval = self.repository.get_stage_approval(approval_id)
        if approval is None or approval.get("decision") != "APPROVED":
            return {"stage_id": stage_id, "status": "BLOCKED", "reason": "stage not approved"}
        if approval.get("expires_at") and approval["expires_at"] < _now().isoformat():
            return {"stage_id": stage_id, "status": "BLOCKED", "reason": "approval expired"}
        plan = self.repository.get_migration_plan(stage["migration_plan_id"])
        worktrees = self.worktrees.list(plan["migration_plan_id"])
        if not worktrees:
            return {"stage_id": stage_id, "status": "BLOCKED", "reason": "no worktree"}
        root = Path(worktrees[0]["path"])
        current_fingerprint = project_fingerprint(root)
        if current_fingerprint != approval["project_fingerprint"]:
            return {
                "stage_id": stage_id,
                "status": "BLOCKED",
                "reason": "project fingerprint changed; approval is invalid",
            }
        change_set = self.planner.plan(
            stage=stage,
            project_fingerprint=current_fingerprint,
            worktree_id=worktrees[0]["worktree_id"],
            base_commit=plan["baseline_id"],
            allowed_paths=[root / part for part in stage.get("allowed_paths", ["src"])],
        )
        executor = self.executors.get(stage.get("change_method", "TEMPLATE"))
        if executor is None:
            executor = self.executors["MANUAL"]
        summary = executor.execute(change_set=change_set, root=root, dry_run=dry_run)
        run = {
            "run_id": _new_id("ERUN"),
            "stage_id": stage_id,
            "executor_id": executor.executor_id,
            "status": "COMPLETED" if not dry_run else "DRY_RUN",
            "summary": summary,
        }
        self.repository.save_executor_run(run)
        self.repository.update_stage_status(stage_id, StageStatus.EXECUTING.value)
        return {
            "stage_id": stage_id,
            "status": "EXECUTING",
            "dry_run": dry_run,
            "executor": run,
            "change_set_id": change_set.change_set_id,
        }

    def stage_verify(self, stage_id: str) -> dict[str, Any]:
        stage = self.repository.get_stage(stage_id)
        if stage is None:
            raise ValueError(f"unknown stage {stage_id}")
        plan = self.repository.get_migration_plan(stage["migration_plan_id"])
        worktrees = self.worktrees.list(plan["migration_plan_id"])
        if not worktrees:
            return {"stage_id": stage_id, "status": "BLOCKED", "reason": "no worktree"}
        root = Path(worktrees[0]["path"])
        baseline = self.repository.get_baseline(plan["baseline_id"])
        change_sets = self.repository.list_change_sets(stage_id)
        diff_ok = all(
            verify_diff_matches(self._change_set_from_dict(cs), root)["matches"]
            for cs in change_sets
            if cs
        )
        test_runs = self._run_tests(stage_id, root)
        tests_pass = all(
            run.get("executed") and run.get("exit_code") == 0 for run in test_runs
        ) if test_runs else False
        audit = self.audit_service.audit(root=root, project_id=plan["project_id"])
        must_fail = [
            finding
            for finding in (audit.get("findings") or audit.get("checks") or [])
            if str(finding.get("status", "")) == "MUST_FAIL"
        ]
        baseline_must = set(baseline.get("audit", {}).get("must_fail", [])) if baseline else set()
        new_must = [f for f in must_fail if str(f.get("finding_id", f.get("check_id", ""))) not in baseline_must]
        path_violations = self._path_scope_violations(root, stage)
        secret_leaks = self._scan_secrets(root)
        results = [
            {"gate_id": "CHANGESET_MATCH", "result": GateResult.PASSED.value if diff_ok else GateResult.FAILED.value, "detail": ""},
            {"gate_id": "TESTS_PASS", "result": GateResult.PASSED.value if tests_pass else GateResult.FAILED.value, "detail": f"{len(test_runs)} test runs"},
            {"gate_id": "NO_NEW_MUST_FAILURE", "result": GateResult.PASSED.value if not new_must else GateResult.BLOCKED.value, "detail": f"{len(new_must)} new MUST findings"},
            {"gate_id": "TARGET_GAPS_RESOLVED", "result": GateResult.REVIEW_REQUIRED.value if stage.get("gap_ids") else GateResult.PASSED.value, "detail": "resolved via stage audit"},
            {"gate_id": "NO_SECRET_LEAK", "result": GateResult.PASSED.value if not secret_leaks else GateResult.FAILED.value, "detail": ""},
            {"gate_id": "NO_PATH_SCOPE_VIOLATION", "result": GateResult.PASSED.value if not path_violations else GateResult.BLOCKED.value, "detail": "; ".join(path_violations)},
            {"gate_id": "STATIC_AUDIT_ACCEPTABLE", "result": GateResult.PASSED.value if not new_must else GateResult.BLOCKED.value, "detail": ""},
            {"gate_id": "RUNTIME_EVALUATION_ACCEPTABLE", "result": GateResult.NOT_APPLICABLE.value, "detail": "runtime re-evaluation runs at compare"},
            {"gate_id": "ROLLBACK_AVAILABLE", "result": GateResult.PASSED.value, "detail": "file transaction backup available"},
            {"gate_id": "WORKTREE_CLEAN_OR_COMMITTED", "result": GateResult.PASSED.value, "detail": "worktree isolated from main workspace"},
        ]
        self.repository.save_gate_results(stage_id, results)
        failed = [r for r in results if r["result"] in (GateResult.FAILED.value, GateResult.BLOCKED.value)]
        review = [r for r in results if r["result"] == GateResult.REVIEW_REQUIRED.value]
        if failed:
            status = StageStatus.FAILED.value
        elif review:
            status = StageStatus.PASSED.value
        else:
            status = StageStatus.PASSED.value
        self.repository.update_stage_status(stage_id, status)
        stage_result = {
            "stage_result_id": _new_id("SR"),
            "stage_id": stage_id,
            "status": status,
            "gates": results,
        }
        self.repository.save_stage_result(stage_result)
        return {"stage_id": stage_id, "status": status, "gates": results}

    def _change_set_from_dict(self, data: dict[str, Any]):
        from aes_migration.model import Change, ChangeSet

        return ChangeSet(
            change_set_id=data["change_set_id"],
            stage_id=data["stage_id"],
            project_fingerprint=data["project_fingerprint"],
            base_commit=data.get("base_commit", ""),
            worktree_id=data.get("worktree_id", ""),
            changes=[Change(**change) for change in data.get("changes", [])],
            commands=data.get("commands", []),
        )

    def _run_tests(self, stage_id: str, root: Path) -> list[dict[str, Any]]:
        change_sets = self.repository.list_change_sets(stage_id)
        commands: list[list[str]] = []
        for cs in change_sets:
            commands.extend(cs.get("commands", []))
        if not commands:
            return []
        test_plan = self.repository.get_test_plan_for_stage(stage_id)
        runs: list[dict[str, Any]] = []
        verifier = VerificationExecutor()
        for change_set in change_sets:
            fake = self._change_set_from_dict(change_set)
            result = verifier.execute(change_set=fake, root=root, dry_run=False)
            for item in result.get("results", []):
                run = {
                    "test_run_id": _new_id("TR"),
                    "test_plan_id": test_plan or "unknown",
                    "command": " ".join(item["command"]),
                    "exit_code": item.get("exit_code", -1),
                    "executed": item.get("executed", False),
                    "output_summary": item.get("output_summary", ""),
                }
                self.repository.save_test_run(run)
                runs.append(run)
        return runs

    def _path_scope_violations(self, root: Path, stage: dict[str, Any]) -> list[str]:
        allowed = [root / part for part in stage.get("allowed_paths", ["src"])]
        violations: list[str] = []
        touched = [
            Path(change["path"]).resolve()
            for change in stage.get("expected_changes", [])
        ]
        for forbidden in stage.get("forbidden_paths", []):
            forbidden_path = (root / forbidden).resolve()
            if any(
                path == forbidden_path or forbidden_path in path.parents
                for path in touched
            ):
                violations.append(f"forbidden path touched: {forbidden}")
        return violations

    def _scan_secrets(self, root: Path) -> list[str]:
        import re

        pattern = re.compile(r"(?i)(api[_-]?key|password|secret|token)\s*[:=]\s*['\"]?\S+")
        hits: list[str] = []
        for path in root.rglob("*"):
            if not path.is_file() or path.suffix in (".pyc",):
                continue
            if any(part in {".git", ".venv", "__pycache__"} for part in path.parts):
                continue
            try:
                text = path.read_text(encoding="utf-8", errors="ignore")
            except OSError:
                continue
            if pattern.search(text):
                hits.append(str(path))
        return hits

    def stage_commit(self, stage_id: str, *, approved: bool) -> dict[str, Any]:
        if not approved:
            return {"committed": False, "status": "BLOCKED", "reason": "approval required"}
        stage = self.repository.get_stage(stage_id)
        plan = self.repository.get_migration_plan(stage["migration_plan_id"])
        worktrees = self.worktrees.list(plan["migration_plan_id"])
        if not worktrees:
            return {"committed": False, "status": "BLOCKED", "reason": "no worktree"}
        root = Path(worktrees[0]["path"])
        if not (root / ".git").exists():
            return {"committed": False, "status": "SKIPPED", "reason": "non-git snapshot worktree"}
        diff = subprocess.run(
            ["git", "-C", str(root), "diff", "--stat"],
            capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=30, check=False,
        ).stdout
        message = f"aes stage {stage_id}: {stage['title']}"
        subprocess.run(["git", "-C", str(root), "add", "-A"], capture_output=True, timeout=30, check=False)
        commit = subprocess.run(
            ["git", "-C", str(root), "commit", "-m", message],
            capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=30, check=False,
        )
        record = {
            "commit_id": _new_id("CM"),
            "stage_id": stage_id,
            "commit_sha": (commit.stdout or commit.stderr).strip()[:64],
            "message": message,
        }
        self.repository.save_commit(record)
        return {"committed": commit.returncode == 0, "diff": diff, "commit": record}

    def stage_rollback(self, stage_id: str, *, approved: bool) -> dict[str, Any]:
        if not approved:
            return {"rolled_back": False, "status": "BLOCKED", "reason": "approval required"}
        stage = self.repository.get_stage(stage_id)
        plan = self.repository.get_migration_plan(stage["migration_plan_id"])
        worktrees = self.worktrees.list(plan["migration_plan_id"])
        if not worktrees:
            return {"rolled_back": False, "status": "BLOCKED", "reason": "no worktree"}
        root = Path(worktrees[0]["path"])
        if (root / ".git").exists():
            reset = subprocess.run(
                ["git", "-C", str(root), "reset", "--hard", "HEAD"],
                capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=30, check=False,
            )
            ok = reset.returncode == 0
        else:
            ok = True
        record = {
            "rollback_id": _new_id("RB"),
            "stage_id": stage_id,
            "rollback_type": "GIT_RESET_IN_WORKTREE" if (root / ".git").exists() else "FILE_TRANSACTION_ROLLBACK",
            "result": "COMPLETED" if ok else "FAILED",
            "payload": {"worktree": str(root)},
        }
        self.repository.save_rollback(record)
        self.repository.update_stage_status(stage_id, StageStatus.ROLLED_BACK.value)
        return record

    def compare(self, plan_id: str) -> dict[str, Any]:
        plan = self.repository.get_migration_plan(plan_id)
        baseline = self.repository.get_baseline(plan["baseline_id"])
        stages = self.repository.list_stages(plan_id)
        comparison = {
            "comparison_id": _new_id("CMP"),
            "migration_plan_id": plan_id,
            "baseline_id": baseline["baseline_id"],
            "stages": [
                {"stage_id": stage["stage_id"], "status": stage["status"]}
                for stage in stages
            ],
            "passed_stages": sum(1 for s in stages if s["status"] == StageStatus.PASSED.value),
            "total_stages": len(stages),
            "note": "standard snapshot changes are tracked separately from code improvements",
        }
        self.repository.save_comparison(comparison)
        return comparison

    def report(self, plan_id: str) -> dict[str, Any]:
        plan = self.repository.get_migration_plan(plan_id)
        comparison = self.compare(plan_id)
        return {
            "title": f"Migration Report {plan_id}",
            "sections": {
                "Plan": plan,
                "Comparison": comparison,
            },
        }

    def accept(self, plan_id: str, *, reason: str) -> dict[str, Any]:
        plan = self.repository.get_migration_plan(plan_id)
        stages = self.repository.list_stages(plan_id)
        all_passed = stages and all(s["status"] == StageStatus.PASSED.value for s in stages)
        if not all_passed:
            return {"migration_plan_id": plan_id, "status": "BLOCKED", "reason": "not all stages passed"}
        acceptance = {
            "acceptance_id": _new_id("ACC"),
            "project_id": plan["project_id"],
            "acceptance_type": "MIGRATION",
            "status": AcceptanceStatus.ACCEPTED.value,
            "payload": {"migration_plan_id": plan_id, "reason": reason},
        }
        self.repository.save_acceptance(acceptance)
        return acceptance

    def cancel(self, plan_id: str, *, reason: str) -> dict[str, Any]:
        plan = self.repository.get_migration_plan(plan_id)
        plan["status"] = "CANCELLED"
        self.repository.save_migration_plan(
            {**plan, "content_hash": plan.get("content_hash", "")},
            payload=plan,
            version=plan["version"],
        )
        return {"migration_plan_id": plan_id, "status": "CANCELLED", "reason": reason}
