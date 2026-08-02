"""Workflow DSL: YAML loading and content hashing."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

from aes_workflows.errors import workflow_invalid
from aes_workflows.model.enums import StepType, WorkflowStatus
from aes_workflows.model.types import WorkflowDefinition, WorkflowStep
from aes_workflows.util import normalize_text, stable_hash


def workflow_content_hash(definition: WorkflowDefinition) -> str:
    payload = "\x1f".join(
        [
            definition.workflow_id,
            definition.version,
            normalize_text(definition.name),
            normalize_text(definition.description),
            "\x1e".join(sorted(definition.trigger_intents)),
            "\x1e".join(sorted(definition.required_capabilities)),
            "\x1e".join(sorted(definition.standard_dependencies)),
            "\x1e".join(sorted(definition.knowledge_dependencies)),
            "\x1e".join(
                f"{step.step_id}\x1d{step.step_type.value}\x1d{step.title}"
                + "\x1d".join(sorted(step.depends_on))
                for step in definition.steps
            ),
            "\x1e".join(sorted(definition.completion_gates and [
                str(gate) for gate in definition.completion_gates
            ] or [])),
        ]
    )
    return stable_hash(payload, length=64)


def load_workflow(path: Path) -> WorkflowDefinition:
    data = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise workflow_invalid("workflow file must be a mapping")
    workflow_id = str(data.get("workflow_id", ""))
    if not workflow_id:
        raise workflow_invalid("workflow_id is required")
    raw_steps = data.get("steps", [])
    if not isinstance(raw_steps, list) or not raw_steps:
        raise workflow_invalid(f"workflow {workflow_id}: steps must be a non-empty list")
    steps = [_step_from_dict(raw, index) for index, raw in enumerate(raw_steps)]
    try:
        status = WorkflowStatus(str(data.get("status", "DRAFT")).upper())
    except ValueError:
        status = WorkflowStatus.DRAFT
    definition = WorkflowDefinition(
        workflow_id=workflow_id,
        version=str(data.get("version", "1.0.0")),
        name=str(data.get("name", workflow_id)),
        title=str(data.get("title", "")),
        description=str(data.get("description", "")),
        purpose=str(data.get("purpose", "")),
        status=status,
        category=str(data.get("category", "")),
        applicable_profiles=list(data.get("applicable_profiles", []) or []),
        applicable_project_states=list(data.get("applicable_project_states", []) or []),
        trigger_intents=list(data.get("trigger_intents", []) or []),
        positive_trigger_examples=list(data.get("positive_trigger_examples", []) or []),
        negative_trigger_examples=list(data.get("negative_trigger_examples", []) or []),
        ambiguous_trigger_examples=list(data.get("ambiguous_trigger_examples", []) or []),
        inputs=list(data.get("inputs", []) or []),
        outputs=list(data.get("outputs", []) or []),
        preconditions=list(data.get("preconditions", []) or []),
        required_capabilities=list(data.get("required_capabilities", []) or []),
        optional_capabilities=list(data.get("optional_capabilities", []) or []),
        standard_dependencies=list(data.get("standard_dependencies", []) or []),
        profile_dependencies=list(data.get("profile_dependencies", []) or []),
        knowledge_dependencies=list(data.get("knowledge_dependencies", []) or []),
        experiment_dependencies=list(data.get("experiment_dependencies", []) or []),
        steps=steps,
        approval_gates=list(data.get("approval_gates", []) or []),
        completion_gates=list(data.get("completion_gates", []) or []),
        failure_policy=str(data.get("failure_policy", "stop")),
        rollback_policy=list(data.get("rollback_policy", []) or []),
        evidence_requirements=list(data.get("evidence_requirements", []) or []),
        security_policy=data.get("security_policy", {}) or {},
        resource_budget=data.get("resource_budget", {}) or {},
        context_budget=int(data.get("context_budget", 8000) or 8000),
        portability=data.get("portability", {}) or {},
        maintainer=str(data.get("maintainer", "aes")),
        introduced_in=str(data.get("introduced_in", "")),
    )
    object.__setattr__(definition, "content_hash", workflow_content_hash(definition))
    return definition


def _step_from_dict(raw: Any, index: int) -> WorkflowStep:
    if not isinstance(raw, dict):
        raise workflow_invalid(f"step {index} is not a mapping")
    step_id = str(raw.get("step_id", f"step-{index:02d}"))
    try:
        step_type = StepType(str(raw.get("step_type", "INSTRUCTION")).upper())
    except ValueError:
        raise workflow_invalid(f"step {step_id}: unknown step_type") from None
    retry = raw.get("retry_policy", {}) or {}
    return WorkflowStep(
        step_id=step_id,
        step_type=step_type,
        title=str(raw.get("title", step_id)),
        description=str(raw.get("description", "")),
        inputs=list(raw.get("inputs", []) or []),
        outputs=list(raw.get("outputs", []) or []),
        depends_on=list(raw.get("depends_on", []) or []),
        condition=str(raw.get("condition", "")),
        command=list(raw.get("command", []) or []),
        arguments=raw.get("arguments", {}) or {},
        capability=str(raw.get("capability", "")),
        timeout=int(raw.get("timeout", 120) or 120),
        retry_policy=retry,
        failure_policy=str(raw.get("failure_policy", "stop")),
        approval_required=bool(raw.get("approval_required", False)),
        evidence_required=bool(raw.get("evidence_required", False)),
        artifacts=list(raw.get("artifacts", []) or []),
        security_classification=str(raw.get("security_classification", "LOW")),
        max_iterations=int(raw.get("max_iterations", 0) or 0),
    )
