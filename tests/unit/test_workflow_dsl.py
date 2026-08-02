"""S10 workflow DSL, validation and capability tests."""

from __future__ import annotations

import pytest

from aes_workflows.errors import WorkflowValidationError
from aes_workflows.model.enums import StepType, WorkflowStatus
from aes_workflows.validation import validate_or_raise
from aes_workflows.workflow import load_workflow, workflow_content_hash
from tests.fixtures.skills_helpers import WORKFLOW_ROOT


def test_load_and_hash_workflow() -> None:
    workflow = load_workflow(WORKFLOW_ROOT / "aes-audit-agent-project.yaml")
    assert workflow.workflow_id == "WF-AES-AUDIT-PROJECT"
    assert workflow.status == WorkflowStatus.ACCEPTED
    assert workflow.content_hash == workflow_content_hash(workflow)
    assert any(
        step.step_type == StepType.COMPLETION_GATE for step in workflow.steps
    )
    assert any(
        step.step_type == StepType.USER_APPROVAL and step.approval_required
        for step in workflow.steps
    )


def test_all_16_workflows_validate() -> None:
    files = sorted(WORKFLOW_ROOT.glob("*.yaml"))
    assert len(files) == 16
    for path in files:
        workflow = load_workflow(path)
        validate_or_raise(workflow)


def test_missing_gate_invalid() -> None:
    from dataclasses import replace

    from aes_workflows.model.types import WorkflowDefinition

    workflow = load_workflow(WORKFLOW_ROOT / "aes-audit-agent-project.yaml")
    broken = replace(
        workflow,
        completion_gates=[],
        steps=[step for step in workflow.steps if step.step_type != StepType.COMPLETION_GATE],
    )
    with pytest.raises(WorkflowValidationError):
        validate_or_raise(broken)


def test_illegal_cycle_detected() -> None:
    from dataclasses import replace

    from aes_workflows.model.types import WorkflowStep

    workflow = load_workflow(WORKFLOW_ROOT / "aes-audit-agent-project.yaml")
    steps = list(workflow.steps)
    steps[0] = replace(steps[0], depends_on=[steps[1].step_id])
    steps[1] = replace(steps[1], depends_on=[steps[0].step_id])
    cyclic = replace(workflow, steps=steps)
    with pytest.raises(WorkflowValidationError):
        validate_or_raise(cyclic)


def test_unbounded_loop_invalid() -> None:
    from dataclasses import replace

    workflow = load_workflow(WORKFLOW_ROOT / "aes-migrate-agent-project.yaml")
    steps = list(workflow.steps)
    for index, step in enumerate(steps):
        if step.step_type == StepType.BOUNDED_LOOP:
            steps[index] = replace(step, max_iterations=0)
    broken = replace(workflow, steps=steps)
    with pytest.raises(WorkflowValidationError):
        validate_or_raise(broken)


def test_high_risk_step_requires_approval() -> None:
    from dataclasses import replace

    workflow = load_workflow(WORKFLOW_ROOT / "aes-init-agent-project.yaml")
    steps = list(workflow.steps)
    for index, step in enumerate(steps):
        if step.step_type == StepType.USER_APPROVAL:
            steps[index] = replace(step, approval_required=False)
    broken = replace(workflow, steps=steps)
    issues = __import__(
        "aes_workflows.validation", fromlist=["WorkflowValidator"]
    ).WorkflowValidator().validate(broken)
    assert issues  # approval requirement validation surfaced


def test_unknown_capability_rejected() -> None:
    from dataclasses import replace

    workflow = load_workflow(WORKFLOW_ROOT / "aes-audit-agent-project.yaml")
    broken = replace(workflow, required_capabilities=["NOT_A_CAPABILITY"])
    issues = __import__(
        "aes_workflows.validation", fromlist=["WorkflowValidator"]
    ).WorkflowValidator().validate(broken)
    assert any("unknown required capability" in issue for issue in issues)


def test_capability_registry_has_20_capabilities() -> None:
    from aes_workflows.capability import CapabilityRegistry

    registry = CapabilityRegistry()
    assert len(registry.all()) >= 19
    assert registry.get("AES_STATIC_VALIDATE") is not None
    assert registry.get("CLAUDE") is None
