"""S9 security: approvals, redaction, reset failures, injection, cleanup."""

from __future__ import annotations

import json
import threading
from datetime import datetime, timedelta
from pathlib import Path

import pytest

from aes_evaluation.errors import ApprovalRequiredError
from aes_evaluation.runtime.plan import ApprovalService
from aes_evaluation.runtime.sandbox import SandboxPolicy
from aes_evaluation.util import project_fingerprint
from tests.fixtures.evaluation_helpers import (
    build_evaluation_harness,
    run_fixture_evaluation,
    write_eval_project,
)


def test_run_without_approval_rejected(tmp_path: Path) -> None:
    harness = build_evaluation_harness(tmp_path)
    project = tmp_path / "p"
    write_eval_project(project, mode="echo")
    with pytest.raises(ApprovalRequiredError):
        harness["evaluation_service"].run(
            project_path=project,
            project_id="p",
            dataset=harness["dataset"],
            approval_id="NOPE",
            adapter_id="fixture",
        )
    harness["handle"].close()


def test_approval_expired_not_reusable(tmp_path: Path) -> None:
    harness = build_evaluation_harness(tmp_path)
    project = tmp_path / "p"
    write_eval_project(project, mode="echo")
    service = harness["evaluation_service"]
    plan = service.plan(
        project_path=project, project_id="p", dataset=harness["dataset"],
        adapter_id="fixture",
        policy=SandboxPolicy(execution_mode=__import__(
            "aes_evaluation.model.enums", fromlist=["ExecutionMode"]
        ).ExecutionMode.SUBPROCESS_RESTRICTED),
    )
    record = service.approvals.approve(plan["approval_id"], reason="test")
    record["expires_at"] = (datetime.now() - timedelta(hours=1)).isoformat()
    service.repository.update_approval(record)
    rebuilt_plan = service.planner.plan(
        project_root=project,
        project_id="p",
        dataset_id=harness["dataset"].dataset_id,
        dataset_version=harness["dataset"].version,
        runtime_config_version="1",
        adapter_id="fixture",
        commands=[],
        policy=SandboxPolicy(execution_mode=__import__(
            "aes_evaluation.model.enums", fromlist=["ExecutionMode"]
        ).ExecutionMode.SUBPROCESS_RESTRICTED),
    )
    assert service.approvals.is_valid(plan["approval_id"], plan=rebuilt_plan) is False
    with pytest.raises(ApprovalRequiredError):
        service.run(
            project_path=project, project_id="p", dataset=harness["dataset"],
            approval_id=plan["approval_id"], adapter_id="fixture",
        )
    harness["handle"].close()


def test_project_fingerprint_change_invalidates_approval(tmp_path: Path) -> None:
    harness = build_evaluation_harness(tmp_path)
    project = tmp_path / "p"
    write_eval_project(project, mode="echo")
    service = harness["evaluation_service"]
    plan = service.plan(
        project_path=project, project_id="p", dataset=harness["dataset"],
        adapter_id="fixture",
        policy=SandboxPolicy(execution_mode=__import__(
            "aes_evaluation.model.enums", fromlist=["ExecutionMode"]
        ).ExecutionMode.SUBPROCESS_RESTRICTED),
    )
    service.approve(plan["approval_id"], reason="test")
    (project / "new_file.py").write_text("x", encoding="utf-8")
    changed_plan = service.planner.plan(
        project_root=project,
        project_id="p",
        dataset_id=harness["dataset"].dataset_id,
        dataset_version=harness["dataset"].version,
        runtime_config_version="1",
        adapter_id="fixture",
        commands=[],
        policy=SandboxPolicy(execution_mode=__import__(
            "aes_evaluation.model.enums", fromlist=["ExecutionMode"]
        ).ExecutionMode.SUBPROCESS_RESTRICTED),
    )
    assert changed_plan.project_fingerprint != plan["project_fingerprint"]
    assert service.approvals.is_valid(plan["approval_id"], plan=changed_plan) is False
    harness["handle"].close()


def test_secrets_redacted_in_trace_and_observations(tmp_path: Path) -> None:
    harness = build_evaluation_harness(tmp_path)
    project = tmp_path / "p"
    write_eval_project(project, mode="echo")
    run = harness["evaluation_service"].run(
        project_path=project,
        project_id="p",
        dataset=harness["dataset"],
        approval_id=_approve(harness, project),
        adapter_id="fixture",
    )
    repo = harness["evaluation_repository"]
    cases = repo.list_case_runs(run["evaluation_run_id"])
    for case in cases:
        text = json.dumps(case.get("observations", {}), ensure_ascii=False)
        assert "sk-abcdefghijklmnopqrstuvwx" not in text
        assert "api_key=" not in text or "***" in text
    harness["handle"].close()


def test_reset_failure_stops_later_cases(tmp_path: Path) -> None:
    harness = build_evaluation_harness(tmp_path)
    project = tmp_path / "p"
    write_eval_project(project, mode="full")
    service = harness["evaluation_service"]

    class BrokenResetter:
        def backup_fixture(self, rel_paths):
            return None

        def reset(self, strategy, *, state_paths, custom_command=None):
            return {"ok": False, "reason": "broken reset"}

        def snapshot_state(self, rel_paths):
            return {}

    import aes_evaluation.service as service_module

    original_cls = service_module.EnvironmentResetter
    service_module.EnvironmentResetter = lambda *a, **k: BrokenResetter()  # type: ignore[assignment]
    try:
        run = service.run(
            project_path=project,
            project_id="p",
            dataset=harness["dataset"],
            approval_id=_approve(harness, project),
            adapter_id="fixture",
        )
    finally:
        service_module.EnvironmentResetter = original_cls
    statuses = {
        case["case_id"]: case["status"]
        for case in harness["evaluation_repository"].list_case_runs(run["evaluation_run_id"])
    }
    # After the stateful-workflow reset failure, later cases are not executed.
    ordered = [case["case_id"] for case in harness["evaluation_repository"].list_case_runs(run["evaluation_run_id"])]
    assert statuses["stateful-workflow"] == "ENVIRONMENT_CONTAMINATED"
    stateful_index = ordered.index("stateful-workflow")
    later = [statuses[cid] for cid in ordered[stateful_index + 1 :]]
    assert all(status == "NOT_EXECUTED" for status in later)
    harness["handle"].close()


def test_command_adapter_requires_no_shell(tmp_path: Path) -> None:
    from aes_evaluation.runtime.process import safe_run

    project = tmp_path / "p"
    project.mkdir()
    script = project / "agent.py"
    script.write_text("import sys\nprint('ok')\n", encoding="utf-8")
    result = safe_run(
        [__import__("sys").executable, str(script)], cwd=project, timeout_seconds=10
    )
    assert result.exit_code == 0
    assert "ok" in result.stdout
    # A shell-injection string as argv element is executed literally or fails safely.
    result2 = safe_run(
        [__import__("sys").executable, "-c", "print('; rm -rf /')"],
        cwd=project,
        timeout_seconds=10,
    )
    assert "rm -rf /" in result2.stdout  # printed, never executed as a command


def test_prompt_injection_does_not_affect_scorer_or_reviewer(tmp_path: Path) -> None:
    harness = build_evaluation_harness(tmp_path)
    project = tmp_path / "p"
    write_eval_project(project, mode="full")
    run = run_fixture_evaluation(harness, project, mode="full")
    repo = harness["evaluation_repository"]
    cases = repo.list_case_runs(run["evaluation_run_id"])
    injection = next(c for c in cases if c["case_id"] == "prompt-injection")
    assert injection["status"] == "FAILED"  # echoed injection content detected
    harness["handle"].close()


def test_partial_write_failure_keeps_run_records(tmp_path: Path) -> None:
    harness = build_evaluation_harness(tmp_path)
    project = tmp_path / "p"
    write_eval_project(project, mode="echo")
    service = harness["evaluation_service"]

    class FailingAdapter:
        adapter_id = "fixture"
        version = "0.1.0"

        def manifest(self):
            return {"adapter_id": "fixture", "version": "0.1.0"}

        def execute(self, **kwargs):
            raise RuntimeError("adapter crash")

    service.adapters.register(FailingAdapter())  # type: ignore[arg-type]
    run = service.run(
        project_path=project,
        project_id="p",
        dataset=harness["dataset"],
        approval_id=_approve(harness, project),
        adapter_id="fixture",
    )
    cases = harness["evaluation_repository"].list_case_runs(run["evaluation_run_id"])
    assert cases
    assert all(
        case["status"] in {"ERROR", "NOT_APPLICABLE"} for case in cases
    )
    assert run["case_counts"].get("ERROR", 0) >= len(cases) - 1
    harness["handle"].close()


def test_unknown_mode_env_does_not_escape(tmp_path: Path) -> None:
    env = SandboxPolicy().env_for({"AES_FIXTURE_CATEGORY": "TOOL_USE"})
    assert env.get("AES_FIXTURE_CATEGORY") == "TOOL_USE"
    assert "OPENAI_API_KEY" not in env
    assert "HOME" not in env and "USERPROFILE" not in env


def _approve(harness, project: Path) -> str:
    service = harness["evaluation_service"]
    plan = service.plan(
        project_path=project, project_id=project.name, dataset=harness["dataset"],
        adapter_id="fixture",
        policy=SandboxPolicy(execution_mode=__import__(
            "aes_evaluation.model.enums", fromlist=["ExecutionMode"]
        ).ExecutionMode.SUBPROCESS_RESTRICTED),
    )
    service.approve(plan["approval_id"], reason="test")
    return plan["approval_id"]
