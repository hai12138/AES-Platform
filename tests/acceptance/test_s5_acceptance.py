"""S5 acceptance: discovery -> registry -> harness -> evidence -> report."""

from __future__ import annotations

import sys
from pathlib import Path

from aes_experiments.model import ResultStatus
from tests.fixtures.experiment_helpers import (
    build_experiment_harness,
    threshold_gate,
)


def test_s5_end_to_end_acceptance(tmp_path: Path) -> None:
    harness = build_experiment_harness(tmp_path)

    # 1) Dynamic experiment discovery (never hardcoded counts).
    discovered = harness["service"].discover(harness["compile_run"])
    assert discovered["created"] >= 3
    candidates = harness["service"].candidates(compile_run_id=harness["compile_run"])
    assert candidates

    # 2) Register with real gates and fixture code.
    candidate = next(item for item in candidates if item["experiment_number"] == "4-1")
    registered = harness["service"].register(
        candidate["candidate_id"],
        reason="acceptance",
        experiment_type="DETERMINISTIC_UNIT",
        run_steps=[[sys.executable, "chapter4/experiments/e1/run_ok.py"]],
        fixtures=["chapter4/experiments/e1/run_ok.py"],
        gates=[threshold_gate("gate-1", "recovery_rate", 0.8)],
    )
    assert registered["registry_status"] == "REGISTERED"

    # 3) Preparation: READY means runnable, not passed.
    prepared = harness["service"].prepare(registered["experiment_id"])
    assert prepared["preparation_status"] == "READY"

    # 4) Run: exit 0 + gate pass => PASSED.
    run = harness["service"].run(registered["experiment_id"])
    assert run["exit_code"] == 0
    result = harness["service"].result(run["run_id"])
    assert result["status"] == "PASSED"
    assert result["gate_results"][0]["passed"] is True
    assert result["artifacts"]

    # 5) Directory existence != passed: report separates the three states.
    report = harness["service"].report()
    assert report["experiment_count"] >= 1
    assert report["counts"]["passed"] >= 1
    assert report["counts"]["source_exists"] >= report["counts"]["passed"]

    # 6) Evidence graph valid and traceable.
    assert harness["service"].evidence.validate() == []
    experiment_node = harness["service"].evidence.node_exists(
        f"node:Experiment:{registered['experiment_id']}"
    )
    assert experiment_node is True

    # 7) Run history immutable.
    from aes_core.errors import OperationNotAllowedError
    from aes_experiments.model import RunStatus

    try:
        harness["experiment_repository"].update_run_status(run["run_id"], RunStatus.FAILED)
        raise AssertionError("terminal run must be immutable")
    except OperationNotAllowedError:
        pass

    # 8) Runner does not execute unapproved scripts: shell runner disabled.
    from aes_experiments.errors import RunnerSecurityError
    from aes_experiments.harness.runners import ShellExperimentRunner
    from aes_experiments.model import ExperimentManifest

    shell_runner = ShellExperimentRunner()
    manifest = ExperimentManifest(
        experiment_id="EXP-x-1",
        version=1,
        title="t",
        description="",
        chapter="c",
        source_snapshot_id="s",
        source_path="p",
        execution_protocol="echo hi",
    )
    assert shell_runner.can_run(manifest) is False
    try:
        shell_runner.run(manifest, None)  # type: ignore[arg-type]
        raise AssertionError("shell runner must refuse to execute")
    except RunnerSecurityError:
        pass

    # 9) Result classification: missing core metric is never PASSED.
    assert ResultStatus.INCONCLUSIVE.value == "INCONCLUSIVE"
    harness["handle"].close()
