"""Concrete experiment runners (S5)."""

from __future__ import annotations

from pathlib import Path

from aes_experiments.errors import RunnerSecurityError
from aes_experiments.harness.base import ExperimentRunner, RunOutcome, Workspace
from aes_experiments.harness.process import ProcessRunner
from aes_experiments.model import ExperimentManifest, ExperimentType, RunnerExecutionMode


class RegistrationOnlyRunner(ExperimentRunner):
    """Runner for registration-only experiments (no execution)."""

    runner_id = "registration-only"
    runner_version = "0.1.0"

    def can_run(self, manifest: ExperimentManifest) -> bool:
        return not manifest.run_steps and not manifest.setup_steps

    def run(self, manifest: ExperimentManifest, workspace: Workspace) -> RunOutcome:
        return RunOutcome(
            exit_code=None,
            completed=True,
            timed_out=False,
            interrupted=False,
            error="registration only; no code executed",
        )


class ProcessExperimentRunner(ExperimentRunner):
    """Runs setup + run steps as argv arrays inside the workspace."""

    runner_id = "controlled-subprocess"
    runner_version = "0.1.0"

    def __init__(self, process_runner: ProcessRunner | None = None) -> None:
        self.process = process_runner or ProcessRunner()

    def can_run(self, manifest: ExperimentManifest) -> bool:
        return bool(manifest.run_steps or manifest.setup_steps)

    def run(self, manifest: ExperimentManifest, workspace: Workspace) -> RunOutcome:
        stdout_path = Path(workspace.artifacts_dir) / "stdout.log"
        stderr_path = Path(workspace.artifacts_dir) / "stderr.log"
        steps = [*manifest.setup_steps, *manifest.run_steps]
        final: RunOutcome | None = None
        for step in steps:
            outcome = self.process.run(
                list(step),
                cwd=Path(workspace.root),
                timeout=manifest.timeout,
                stdout_path=stdout_path,
                stderr_path=stderr_path,
            )
            final = outcome
            if outcome.timed_out or outcome.interrupted or outcome.exit_code != 0:
                break
        if final is None:
            return RunOutcome(
                exit_code=None,
                completed=True,
                timed_out=False,
                interrupted=False,
                stdout_path=str(stdout_path),
                stderr_path=str(stderr_path),
                error="no steps executed",
            )
        return RunOutcome(
            exit_code=final.exit_code,
            completed=final.completed,
            timed_out=final.timed_out,
            interrupted=final.interrupted,
            stdout_path=str(stdout_path),
            stderr_path=str(stderr_path),
            error=final.error,
            resource_usage=final.resource_usage,
        )


class ShellExperimentRunner(ExperimentRunner):
    """High-risk runner: executes manifest strings through a shell.

    Disabled by default; requires an explicit SHELL_RUNNER approval and
    `allow_shell=True` at construction time.
    """

    runner_id = "shell"
    runner_version = "0.1.0"

    def __init__(self, *, allow_shell: bool = False) -> None:
        self.allow_shell = allow_shell

    def can_run(self, manifest: ExperimentManifest) -> bool:
        return self.allow_shell and bool(manifest.execution_protocol)

    def run(self, manifest: ExperimentManifest, workspace: Workspace) -> RunOutcome:
        raise RunnerSecurityError(
            "shell runner is disabled; it requires explicit SHELL_RUNNER approval",
            details={"experiment_id": manifest.experiment_id},
        )


def select_runner(
    manifest: ExperimentManifest,
    runners: dict[str, ExperimentRunner],
) -> ExperimentRunner:
    """Select a runner by experiment policy, never by title/chapter."""
    if not manifest.run_steps and not manifest.setup_steps:
        return runners.get(RegistrationOnlyRunner.runner_id) or RegistrationOnlyRunner()
    if manifest.experiment_type in (
        ExperimentType.MODEL_ASSISTED,
        ExperimentType.TOOL_INTERACTION,
        ExperimentType.RAG_EVALUATION,
    ):
        return runners.get(ProcessExperimentRunner.runner_id) or ProcessExperimentRunner()
    return runners.get(ProcessExperimentRunner.runner_id) or ProcessExperimentRunner()
