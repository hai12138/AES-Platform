"""Workflow data models."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from aes_workflows.model.enums import StepType, WorkflowStatus


@dataclass(frozen=True)
class WorkflowStep:
    step_id: str
    step_type: StepType
    title: str
    description: str = ""
    inputs: list[str] = field(default_factory=list)
    outputs: list[str] = field(default_factory=list)
    depends_on: list[str] = field(default_factory=list)
    condition: str = ""
    command: list[str] = field(default_factory=list)
    arguments: dict[str, Any] = field(default_factory=dict)
    capability: str = ""
    timeout: int = 120
    retry_policy: dict[str, Any] = field(default_factory=dict)
    failure_policy: str = "stop"
    approval_required: bool = False
    evidence_required: bool = False
    artifacts: list[str] = field(default_factory=list)
    security_classification: str = "LOW"
    max_iterations: int = 0


@dataclass(frozen=True)
class WorkflowDefinition:
    workflow_id: str
    version: str
    name: str
    title: str
    description: str
    purpose: str = ""
    status: WorkflowStatus = WorkflowStatus.DRAFT
    category: str = ""
    applicable_profiles: list[str] = field(default_factory=list)
    applicable_project_states: list[str] = field(default_factory=list)
    trigger_intents: list[str] = field(default_factory=list)
    positive_trigger_examples: list[str] = field(default_factory=list)
    negative_trigger_examples: list[str] = field(default_factory=list)
    ambiguous_trigger_examples: list[str] = field(default_factory=list)
    inputs: list[str] = field(default_factory=list)
    outputs: list[str] = field(default_factory=list)
    preconditions: list[str] = field(default_factory=list)
    required_capabilities: list[str] = field(default_factory=list)
    optional_capabilities: list[str] = field(default_factory=list)
    standard_dependencies: list[str] = field(default_factory=list)
    profile_dependencies: list[str] = field(default_factory=list)
    knowledge_dependencies: list[str] = field(default_factory=list)
    experiment_dependencies: list[str] = field(default_factory=list)
    steps: list[WorkflowStep] = field(default_factory=list)
    approval_gates: list[dict[str, Any]] = field(default_factory=list)
    completion_gates: list[dict[str, Any]] = field(default_factory=list)
    failure_policy: str = "stop"
    rollback_policy: list[str] = field(default_factory=list)
    evidence_requirements: list[str] = field(default_factory=list)
    security_policy: dict[str, Any] = field(default_factory=dict)
    resource_budget: dict[str, Any] = field(default_factory=dict)
    context_budget: int = 8000
    portability: dict[str, Any] = field(default_factory=dict)
    maintainer: str = "aes"
    introduced_in: str = ""
    content_hash: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "workflow_id": self.workflow_id,
            "version": self.version,
            "name": self.name,
            "title": self.title,
            "description": self.description,
            "purpose": self.purpose,
            "status": self.status.value,
            "category": self.category,
            "applicable_profiles": self.applicable_profiles,
            "trigger_intents": self.trigger_intents,
            "positive_trigger_examples": self.positive_trigger_examples,
            "negative_trigger_examples": self.negative_trigger_examples,
            "required_capabilities": self.required_capabilities,
            "optional_capabilities": self.optional_capabilities,
            "standard_dependencies": self.standard_dependencies,
            "knowledge_dependencies": self.knowledge_dependencies,
            "experiment_dependencies": self.experiment_dependencies,
            "steps": [
                {
                    "step_id": step.step_id,
                    "step_type": step.step_type.value,
                    "title": step.title,
                    "depends_on": step.depends_on,
                    "capability": step.capability,
                    "approval_required": step.approval_required,
                    "timeout": step.timeout,
                    "max_iterations": step.max_iterations,
                }
                for step in self.steps
            ],
            "completion_gates": self.completion_gates,
            "failure_policy": self.failure_policy,
            "rollback_policy": self.rollback_policy,
            "context_budget": self.context_budget,
            "content_hash": self.content_hash,
        }


@dataclass(frozen=True)
class WorkflowVersion:
    workflow_id: str
    version: str
    definition: dict[str, Any]
    content_hash: str
    created_at: datetime | None = None
