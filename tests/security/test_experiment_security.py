"""Security tests: injection, env leaks, approvals, path safety, immutability."""

from __future__ import annotations

import sys
from dataclasses import replace

import pytest

from aes_experiments.errors import ApprovalRequiredError, RunnerSecurityError
from aes_experiments.harness.approval import ScopedApprovalProvider
from aes_experiments.harness.environment import build_child_env, is_sensitive_env
from aes_experiments.harness.process import ProcessRunner
from aes_experiments.model import (
    ApprovalDecision,
    ApprovalOperation,
    ApprovalRecord,
    ExperimentManifest,
)
from tests.fixtures.experiment_helpers import (
    RUN_LEAK,
    RUN_SLOW,
    build_experiment_harness,
    register_first_candidate,
    threshold_gate,
)


def test_sensitive_env_detection() -> None:
    assert is_sensitive_env("AWS_SECRET_ACCESS_KEY")
    assert is_sensitive_env("OPENAI_API_KEY")
    assert is_sensitive_env("HTTP_PROXY")
    assert is_sensitive_env("TOKEN")
    assert not is_sensitive_env("PATH")
    assert not is_sensitive_env("LANG")


def test_child_env_drops_credentials(tmp_path, monkeypatch: pytest.MonkeyPatch) -> None:
    import os

    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "super-secret")
    monkeypatch.setenv("HTTP_PROXY", "http://proxy")
    monkeypatch.setenv("PATH", "C:\\windows")
    env = build_child_env(tmp_path)
    assert "super-secret" not in env.values()
    assert "AWS_SECRET_ACCESS_KEY" not in env
    assert "HTTP_PROXY" not in env
    assert env["PATH"] == "C:\\windows"
    assert str(tmp_path) in (env.get("HOME", ""), env.get("USERPROFILE", ""))


def test_shell_runner_disabled_by_default() -> None:
    provider = ScopedApprovalProvider(allow_shell=False)
    manifest = ExperimentManifest(
        experiment_id="EXP-x-1",
        version=1,
        title="t",
        description="",
        chapter="c",
        source_snapshot_id="s",
        source_path="p",
    )
    with pytest.raises(ApprovalRequiredError):
        provider.ensure(manifest, [], "SHELL_RUNNER", "")


def test_approval_scope_and_expiry() -> None:
    provider = ScopedApprovalProvider()
    manifest = ExperimentManifest(
        experiment_id="EXP-x-1",
        version=1,
        title="t",
        description="",
        chapter="c",
        source_snapshot_id="s",
        source_path="p",
    )
    from datetime import datetime, timedelta

    now = datetime.now().astimezone().replace(tzinfo=None)
    expired = ApprovalRecord(
        approval_id="ap-expired",
        experiment_id="EXP-x-1",
        manifest_version=1,
        operation=ApprovalOperation.ENABLE_NETWORK,
        scope="",
        requested_at=now - timedelta(hours=2),
        decision=ApprovalDecision.APPROVED,
        expires_at=now - timedelta(hours=1),
    )
    with pytest.raises(ApprovalRequiredError):
        provider.ensure(manifest, [expired], "ENABLE_NETWORK", "")

    wrong_version = ApprovalRecord(
        approval_id="ap-v2",
        experiment_id="EXP-x-1",
        manifest_version=2,
        operation=ApprovalOperation.ENABLE_NETWORK,
        scope="",
        requested_at=now,
        decision=ApprovalDecision.APPROVED,
        expires_at=now + timedelta(hours=1),
    )
    with pytest.raises(ApprovalRequiredError):
        provider.ensure(manifest, [wrong_version], "ENABLE_NETWORK", "")


def test_env_leak_prevented(tmp_path) -> None:  # noqa: ANN001
    harness = build_experiment_harness(tmp_path)
    harness["service"].discover(harness["compile_run"])
    candidate = next(
        item
        for item in harness["service"].candidates(compile_run_id=harness["compile_run"])
        if item["experiment_number"] == "4-1"
    )
    import os

    os.environ["AWS_SECRET_ACCESS_KEY"] = "should-not-leak"
    os.environ["HTTP_PROXY"] = "http://should-not-leak"
    registered = harness["service"].register(
        candidate["candidate_id"],
        reason="leak test",
        run_steps=[[sys.executable, "chapter4/experiments/e1/run_leak.py"]],
        fixtures=["chapter4/experiments/e1/run_leak.py"],
        gates=[threshold_gate("gate-1", "recovery_rate", 0.8)],
    )
    harness["service"].prepare(registered["experiment_id"])
    run = harness["service"].run(registered["experiment_id"])
    result = harness["service"].result(run["run_id"])
    stdout = next(
        artifact
        for artifact in result["artifacts"]
        if artifact["artifact_type"] == "STDOUT"
    )
    content = open(stdout["local_path"], encoding="utf-8").read()
    assert "should-not-leak" not in content


def test_injection_via_run_step_rejected(tmp_path) -> None:  # noqa: ANN001
    runner = ProcessRunner()
    with pytest.raises(RunnerSecurityError):
        runner.validate_argv(["python", "-c", "$(touch pwned)"], tmp_path)


def test_timeout_cleans_up_process_tree(tmp_path) -> None:  # noqa: ANN001
    harness = build_experiment_harness(tmp_path)
    harness["service"].discover(harness["compile_run"])
    candidate = next(
        item
        for item in harness["service"].candidates(compile_run_id=harness["compile_run"])
        if item["experiment_number"] == "4-1"
    )
    registered = harness["service"].register(
        candidate["candidate_id"],
        reason="timeout test",
        run_steps=[[sys.executable, "chapter4/experiments/e1/run_slow.py"]],
        fixtures=["chapter4/experiments/e1/run_slow.py"],
        gates=[threshold_gate("gate-1", "recovery_rate", 0.8)],
    )
    repository = harness["experiment_repository"]
    version = repository.latest_version(registered["experiment_id"])
    _record, manifest = repository.get_version(registered["experiment_id"], version)
    repository.create_version(
        registered["experiment_id"], version + 1, replace(manifest, timeout=2.0)
    )
    harness["service"].prepare(registered["experiment_id"])
    run = harness["service"].run(registered["experiment_id"])
    assert run["status"] == "TIMED_OUT"
    assert run["termination_reason"] == "TIMED_OUT"


def test_fixture_path_escape_rejected(tmp_path) -> None:  # noqa: ANN001
    harness = build_experiment_harness(tmp_path)
    registered = register_first_candidate(
        harness,
        run_steps=[[sys.executable, "chapter4/experiments/e1/run_ok.py"]],
        fixtures=["../../outside.py"],
        gates=[threshold_gate("gate-1", "recovery_rate", 0.8)],
    )
    harness["service"].prepare(registered["experiment_id"])
    with pytest.raises(Exception):
        harness["service"].run(registered["experiment_id"])


def test_write_outside_workspace_requires_approval(tmp_path) -> None:  # noqa: ANN001
    harness = build_experiment_harness(tmp_path)
    registered = register_first_candidate(
        harness,
        run_steps=[[sys.executable, "chapter4/experiments/e1/run_ok.py"]],
        fixtures=["chapter4/experiments/e1/run_ok.py"],
        gates=[threshold_gate("gate-1", "recovery_rate", 0.8)],
    )
    repository = harness["experiment_repository"]
    version = repository.latest_version(registered["experiment_id"])
    _record, manifest = repository.get_version(registered["experiment_id"], version)
    updated = replace(
        manifest,
        filesystem_policy={"workspace_only": False, "write_outside": True},
        approval_policy=[*manifest.approval_policy, "WRITE_OUTSIDE_WORKSPACE"],
    )
    repository.create_version(registered["experiment_id"], version + 1, updated)
    harness["service"].prepare(registered["experiment_id"])
    with pytest.raises(ApprovalRequiredError):
        harness["service"].run(registered["experiment_id"])
