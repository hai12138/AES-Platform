"""Integration tests: harness execution, gates, artifacts, immutability."""

from __future__ import annotations

import sys

import pytest

from aes_core.errors import OperationNotAllowedError
from aes_experiments.model import ResultStatus, RunStatus
from tests.fixtures.experiment_helpers import (
    build_experiment_harness,
    register_first_candidate,
    threshold_gate,
)


def test_successful_run_passes_gates(tmp_path) -> None:  # noqa: ANN001
    harness = build_experiment_harness(tmp_path)
    registered = register_first_candidate(
        harness,
        run_steps=[[sys.executable, "chapter4/experiments/e1/run_ok.py"]],
        fixtures=["chapter4/experiments/e1/run_ok.py"],
        gates=[threshold_gate("gate-1", "recovery_rate", 0.8)],
    )
    result = harness["service"].run(registered["experiment_id"])
    assert result["status"] == "COMPLETED"
    run_id = result["run_id"]
    result_data = harness["service"].result(run_id)
    assert result_data["status"] == "PASSED"
    assert any(gate["passed"] for gate in result_data["gate_results"])
    assert harness["service"].status(registered["experiment_id"])["latest_result"] == "PASSED"


def test_exit_zero_but_gate_failed(tmp_path) -> None:  # noqa: ANN001
    harness = build_experiment_harness(tmp_path)
    registered = register_first_candidate(
        harness,
        run_steps=[[sys.executable, "chapter4/experiments/e1/run_gate_fail.py"]],
        fixtures=["chapter4/experiments/e1/run_gate_fail.py"],
        gates=[threshold_gate("gate-1", "recovery_rate", 0.8)],
    )
    run = harness["service"].run(registered["experiment_id"])
    assert run["exit_code"] == 0
    result = harness["service"].result(run["run_id"])
    assert result["status"] == "FAILED"
    gate = result["gate_results"][0]
    assert gate["passed"] is False
    assert gate["blocking"] is True


def test_nonzero_exit_is_failed(tmp_path) -> None:  # noqa: ANN001
    harness = build_experiment_harness(tmp_path)
    registered = register_first_candidate(
        harness,
        run_steps=[[sys.executable, "chapter4/experiments/e1/run_fail.py"]],
        fixtures=["chapter4/experiments/e1/run_fail.py"],
        gates=[threshold_gate("gate-1", "recovery_rate", 0.8)],
    )
    run = harness["service"].run(registered["experiment_id"])
    assert run["exit_code"] == 3
    result = harness["service"].result(run["run_id"])
    assert result["status"] == "FAILED"


def test_missing_core_metric_is_inconclusive(tmp_path) -> None:  # noqa: ANN001
    harness = build_experiment_harness(tmp_path)
    registered = register_first_candidate(
        harness,
        run_steps=[[sys.executable, "chapter4/experiments/e1/run_no_metrics.py"]],
        fixtures=["chapter4/experiments/e1/run_no_metrics.py"],
        gates=[threshold_gate("gate-1", "recovery_rate", 0.8)],
    )
    run = harness["service"].run(registered["experiment_id"])
    assert run["exit_code"] == 0
    result = harness["service"].result(run["run_id"])
    assert result["status"] == "INCONCLUSIVE"


def test_nonblocking_gate_failure_is_partial(tmp_path) -> None:  # noqa: ANN001
    harness = build_experiment_harness(tmp_path)
    registered = register_first_candidate(
        harness,
        run_steps=[[sys.executable, "chapter4/experiments/e1/run_ok.py"]],
        fixtures=["chapter4/experiments/e1/run_ok.py"],
        gates=[
            threshold_gate("gate-1", "recovery_rate", 0.8, blocking=True),
            threshold_gate("gate-2", "latency", 1.0, operator="<=", blocking=False),
        ],
    )
    run = harness["service"].run(registered["experiment_id"])
    result = harness["service"].result(run["run_id"])
    assert result["status"] == "PARTIAL"


def test_manual_gate_never_passes(tmp_path) -> None:  # noqa: ANN001
    harness = build_experiment_harness(tmp_path)
    from aes_experiments.model import GateDefinition, GateType

    registered = register_first_candidate(
        harness,
        run_steps=[[sys.executable, "chapter4/experiments/e1/run_ok.py"]],
        fixtures=["chapter4/experiments/e1/run_ok.py"],
        gates=[
            GateDefinition(
                gate_id="manual-1",
                description="human sign-off",
                gate_type=GateType.MANUAL_REVIEW,
                blocking=True,
            )
        ],
    )
    run = harness["service"].run(registered["experiment_id"])
    result = harness["service"].result(run["run_id"])
    assert result["status"] == "INCONCLUSIVE"
    assert result["gate_results"][0]["passed"] is False


def test_timeout_fails_run(tmp_path) -> None:  # noqa: ANN001
    harness = build_experiment_harness(tmp_path)
    registered = register_first_candidate(
        harness,
        run_steps=[[sys.executable, "chapter4/experiments/e1/run_slow.py"]],
        fixtures=["chapter4/experiments/e1/run_slow.py"],
        gates=[threshold_gate("gate-1", "recovery_rate", 0.8)],
    )
    # Patch the manifest timeout to 2s via a version update.
    repository = harness["experiment_repository"]
    version = repository.latest_version(registered["experiment_id"])
    _record, manifest = repository.get_version(registered["experiment_id"], version)
    from dataclasses import replace

    fast = replace(manifest, timeout=2.0)
    repository.create_version(registered["experiment_id"], version + 1, fast, supersedes_version=version)
    run = harness["service"].run(registered["experiment_id"])
    assert run["status"] == "TIMED_OUT"
    result = harness["service"].result(run["run_id"])
    assert result["status"] == "FAILED"


def test_registration_only_run_skipped(tmp_path) -> None:  # noqa: ANN001
    harness = build_experiment_harness(tmp_path)
    registered = register_first_candidate(harness, run_steps=None, fixtures=None)
    run = harness["service"].run(registered["experiment_id"])
    assert run["status"] == "COMPLETED"
    result = harness["service"].result(run["run_id"])
    assert result["status"] == "SKIPPED"


def test_run_requires_ready_preparation(tmp_path) -> None:  # noqa: ANN001
    harness = build_experiment_harness(tmp_path)
    harness["service"].discover(harness["compile_run"])
    candidate = next(
        item for item in harness["service"].candidates() if item["experiment_number"] == "4-1"
    )
    registered = harness["service"].register(
        candidate["candidate_id"],
        reason="ok",
        run_steps=[[sys.executable, "chapter4/experiments/e1/run_ok.py"]],
        gates=[threshold_gate("gate-1", "recovery_rate", 0.8)],
    )
    with pytest.raises(OperationNotAllowedError):
        harness["service"].run(registered["experiment_id"])


def test_cancel_run(tmp_path) -> None:  # noqa: ANN001
    harness = build_experiment_harness(tmp_path)
    registered = register_first_candidate(harness, run_steps=None, fixtures=None)
    repository = harness["experiment_repository"]
    from aes_experiments.model import ExperimentRun, RunStatus

    run = ExperimentRun(
        run_id="RUN-cancel-test",
        experiment_id=registered["experiment_id"],
        manifest_version=1,
        source_snapshot_id=harness["snapshot"].snapshot_id,
        source_commit=None,
        runner_id="registration-only",
        runner_version="0.1.0",
        harness_version="0.1.0",
        workspace_id="ws-cancel",
        status=RunStatus.RUNNING,
    )
    repository.create_run(run)
    cancelled = harness["service"].cancel("RUN-cancel-test", reason="user cancelled")
    assert cancelled["status"] == "CANCELLED"


def test_run_record_immutable_after_terminal(tmp_path) -> None:  # noqa: ANN001
    harness = build_experiment_harness(tmp_path)
    registered = register_first_candidate(
        harness,
        run_steps=[[sys.executable, "chapter4/experiments/e1/run_ok.py"]],
        fixtures=["chapter4/experiments/e1/run_ok.py"],
        gates=[threshold_gate("gate-1", "recovery_rate", 0.8)],
    )
    run = harness["service"].run(registered["experiment_id"])
    assert run["status"] == "COMPLETED"
    with pytest.raises(OperationNotAllowedError):
        harness["experiment_repository"].update_run_status(
            run["run_id"], RunStatus.FAILED
        )
    # A result already exists for the run: persisting a second one must fail
    # (one immutable result per run; no update path exists).
    result = harness["service"].result(run["run_id"])
    from aes_experiments.model import EnvironmentFingerprint, ResultRecord
    from datetime import datetime

    duplicate = ResultRecord(
        result_id="RES-duplicate",
        experiment_id=registered["experiment_id"],
        run_id=run["run_id"],
        status=ResultStatus.PASSED,
        gate_results=[],
        metrics=[],
        artifacts=[],
        environment=EnvironmentFingerprint(**result["environment"]),
        started_at=datetime.now(),
        finished_at=datetime.now(),
        runner_version="0.1.0",
        exit_code=0,
    )
    with pytest.raises(Exception):
        harness["experiment_repository"].persist_result(
            duplicate, metrics=[], gate_results=[], artifacts=[]
        )


def test_artifacts_are_recorded_and_hashed(tmp_path) -> None:  # noqa: ANN001
    harness = build_experiment_harness(tmp_path)
    registered = register_first_candidate(
        harness,
        run_steps=[[sys.executable, "chapter4/experiments/e1/run_ok.py"]],
        fixtures=["chapter4/experiments/e1/run_ok.py"],
        gates=[threshold_gate("gate-1", "recovery_rate", 0.8)],
    )
    run = harness["service"].run(registered["experiment_id"])
    artifacts = harness["service"].artifacts(run["run_id"])
    assert any(artifact["artifact_type"] == "STDOUT" for artifact in artifacts)
    assert any(artifact["artifact_type"] == "METRICS" for artifact in artifacts)
    for artifact in artifacts:
        assert len(artifact["sha256"]) == 64
        assert artifact["complete"] is True


def test_reproduce_matches_original(tmp_path) -> None:  # noqa: ANN001
    harness = build_experiment_harness(tmp_path)
    registered = register_first_candidate(
        harness,
        run_steps=[[sys.executable, "chapter4/experiments/e1/run_ok.py"]],
        fixtures=["chapter4/experiments/e1/run_ok.py"],
        gates=[threshold_gate("gate-1", "recovery_rate", 0.8)],
    )
    run = harness["service"].run(registered["experiment_id"])
    reproduced = harness["service"].reproduce(run["run_id"])
    assert reproduced["reproducible"] is True
    assert reproduced["reproduced_result"] == "PASSED"
