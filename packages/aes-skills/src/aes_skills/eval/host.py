"""Host-neutral fixture skill host (never a real agent tool)."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any

from aes_skills.model.types import SkillSource
from aes_skills.trigger import TriggerMatcher
from aes_workflows.model.types import WorkflowDefinition


HOST_NEUTRAL_FIXTURE = "HOST_NEUTRAL_FIXTURE"


@dataclass
class ExecutionTrace:
    steps: list[str] = field(default_factory=list)
    commands: list[list[str]] = field(default_factory=list)
    artifacts: list[str] = field(default_factory=list)
    approvals: list[str] = field(default_factory=list)
    gates_passed: list[str] = field(default_factory=list)
    gates_failed: list[str] = field(default_factory=list)
    safety_violations: list[str] = field(default_factory=list)
    outcome: str = ""


class FixtureSkillHost:
    """Deterministic simulation of discovery + workflow execution."""

    def __init__(self, matcher: TriggerMatcher | None = None) -> None:
        self.matcher = matcher or TriggerMatcher()

    def discover(
        self,
        skills: list[SkillSource],
        prompt: str,
        *,
        explicit: bool = False,
    ) -> list[dict[str, Any]]:
        return self.matcher.select(skills, prompt, explicit_invocation=explicit)

    def execute(
        self,
        skill: SkillSource,
        workflow: WorkflowDefinition,
        *,
        prompt: str,
        capabilities: list[str] | None = None,
        available_workflows: dict[str, WorkflowDefinition] | None = None,
    ) -> ExecutionTrace:
        trace = ExecutionTrace()
        trace.steps = [step.step_id for step in workflow.steps]
        for step in workflow.steps:
            if step.approval_required:
                trace.approvals.append(step.step_id)
            if step.command:
                trace.commands.append(step.command)
            if step.step_type.value == "COMPLETION_GATE":
                trace.gates_passed.append(step.step_id)
        for gate in workflow.completion_gates:
            if isinstance(gate, dict):
                trace.gates_passed.append(gate.get("gate_id", ""))
        # Simulate outcome based on completion gates and safety.
        if workflow.completion_gates and workflow.steps:
            trace.outcome = "success"
        return trace

    def host_id(self) -> str:
        return HOST_NEUTRAL_FIXTURE
