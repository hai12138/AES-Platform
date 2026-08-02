"""Workflow lifecycle service."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from aes_workflows.capability import CapabilityRegistry
from aes_workflows.errors import workflow_invalid
from aes_workflows.model.enums import WorkflowStatus
from aes_workflows.model.types import WorkflowDefinition
from aes_workflows.storage.repository import WorkflowRepository
from aes_workflows.util import stable_hash
from aes_workflows.validation import WorkflowValidator, validate_or_raise
from aes_workflows.workflow import load_workflow


class WorkflowService:
    def __init__(
        self,
        repository: WorkflowRepository,
        *,
        capability_registry: CapabilityRegistry | None = None,
    ) -> None:
        self.repository = repository
        self.capability_registry = capability_registry or CapabilityRegistry()
        self.validator = WorkflowValidator(self.capability_registry)

    def register_from_directory(self, root: str | Path) -> dict[str, Any]:
        root = Path(root)
        imported = 0
        errors: list[str] = []
        for path in sorted(root.glob("*.yaml")):
            try:
                workflow = load_workflow(path)
                issues = self.validator.validate(workflow)
                if issues:
                    workflow = WorkflowDefinition(
                        **{
                            **workflow.__dict__,
                            "status": WorkflowStatus.REVIEW_REQUIRED,
                        }
                    )
                    self.repository.add_diagnostic(
                        workflow.workflow_id, version=workflow.version,
                        level="ERROR", code="VALIDATION",
                        message="; ".join(issues[:5]),
                    )
                self.repository.upsert_definition(workflow)
                imported += 1
            except Exception as exc:  # noqa: BLE001
                errors.append(f"{path.name}: {exc}")
        return {"imported": imported, "errors": errors}

    def validate(self, workflow_id: str, version: str = "") -> dict[str, Any]:
        workflow = self._load_registered(workflow_id, version)
        issues = self.validator.validate(workflow)
        return {
            "workflow_id": workflow_id,
            "version": workflow.version,
            "valid": not issues,
            "issues": issues,
        }

    def review(self, workflow_id: str, *, decision: str, reason: str) -> dict[str, Any]:
        workflow = self._load_registered(workflow_id)
        if decision == "ACCEPT":
            issues = self.validator.validate(workflow)
            if issues:
                raise workflow_invalid(
                    f"workflow {workflow_id} cannot be accepted: {issues[:3]}"
                )
            self.repository.record_review(
                workflow_id, workflow.version, decision="ACCEPT", reason=reason
            )
            self.repository.set_status(workflow_id, WorkflowStatus.ACCEPTED.value)
        elif decision == "REJECT":
            self.repository.record_review(
                workflow_id, workflow.version, decision="REJECT", reason=reason
            )
            self.repository.set_status(workflow_id, WorkflowStatus.REVIEW_REQUIRED.value)
        else:
            raise workflow_invalid(f"unknown review decision {decision}")
        return {
            "workflow_id": workflow_id,
            "version": workflow.version,
            "decision": decision,
            "status": (
                WorkflowStatus.ACCEPTED.value
                if decision == "ACCEPT"
                else WorkflowStatus.REVIEW_REQUIRED.value
            ),
        }

    def accept(self, workflow_id: str, *, reason: str) -> dict[str, Any]:
        return self.review(workflow_id, decision="ACCEPT", reason=reason)

    def deprecate(self, workflow_id: str, *, reason: str) -> dict[str, Any]:
        self.repository.record_review(
            workflow_id, "", decision="DEPRECATE", reason=reason
        )
        self.repository.set_status(workflow_id, WorkflowStatus.DEPRECATED.value)
        return {"workflow_id": workflow_id, "status": "DEPRECATED"}

    def diff(
        self, workflow_id: str, old_version: str, new_version: str
    ) -> dict[str, Any]:
        old = self.repository.get_workflow(workflow_id, old_version)
        new = self.repository.get_workflow(workflow_id, new_version)
        if old is None or new is None:
            raise workflow_invalid(f"workflow {workflow_id} version missing")
        old_steps = {step["step_id"]: step for step in old.get("steps", [])}
        new_steps = {step["step_id"]: step for step in new.get("steps", [])}
        added = sorted(set(new_steps) - set(old_steps))
        removed = sorted(set(old_steps) - set(new_steps))
        changed = sorted(
            step_id
            for step_id in set(old_steps) & set(new_steps)
            if old_steps[step_id] != new_steps[step_id]
        )
        return {
            "workflow_id": workflow_id,
            "old_version": old_version,
            "new_version": new_version,
            "added_steps": added,
            "removed_steps": removed,
            "changed_steps": changed,
            "content_hash_changed": old.get("content_hash") != new.get("content_hash"),
        }

    def impact(self, workflow_id: str) -> dict[str, Any]:
        workflow = self.repository.get_workflow(workflow_id)
        if workflow is None:
            raise workflow_invalid(f"unknown workflow {workflow_id}")
        return {
            "workflow_id": workflow_id,
            "status": workflow.get("status", ""),
            "version": workflow.get("version", ""),
            "rule_dependencies": workflow.get("standard_dependencies", []),
            "knowledge_dependencies": workflow.get("knowledge_dependencies", []),
            "experiment_dependencies": workflow.get("experiment_dependencies", []),
            "capabilities": workflow.get("required_capabilities", []),
            "steps": len(workflow.get("steps", [])),
        }

    def compile(self, workflow_id: str, version: str = "") -> dict[str, Any]:
        """Compile an ACCEPTED workflow into a canonical compiled definition."""
        workflow = self._load_registered(workflow_id, version)
        if workflow.status != WorkflowStatus.ACCEPTED:
            raise workflow_invalid(
                f"workflow {workflow_id} status {workflow.status.value} is not ACCEPTED"
            )
        compiled_hash = stable_hash(
            workflow.content_hash,
            json.dumps(
                [step.step_type.value for step in workflow.steps],
                sort_keys=True,
            ),
            length=64,
        )
        return {
            "workflow_id": workflow_id,
            "version": workflow.version,
            "status": "COMPILED",
            "steps": [step.step_id for step in workflow.steps],
            "completion_gates": workflow.completion_gates,
            "compiled_hash": compiled_hash,
        }

    def list(self) -> list[dict[str, Any]]:
        return self.repository.list_workflows()

    def _load_registered(
        self, workflow_id: str, version: str = ""
    ) -> WorkflowDefinition:
        data = self.repository.get_workflow(workflow_id, version)
        if data is None:
            raise workflow_invalid(f"unknown workflow {workflow_id}")
        return _definition_from_dict(data)


def _definition_from_dict(data: dict[str, Any]) -> WorkflowDefinition:
    from aes_workflows.model.enums import StepType, WorkflowStatus
    from aes_workflows.model.types import WorkflowStep

    steps = [
        WorkflowStep(
            step_id=step["step_id"],
            step_type=StepType(step["step_type"]),
            title=step["title"],
            description=step.get("description", ""),
            inputs=step.get("inputs", []),
            outputs=step.get("outputs", []),
            depends_on=step.get("depends_on", []),
            condition=step.get("condition", ""),
            command=step.get("command", []),
            capability=step.get("capability", ""),
            timeout=step.get("timeout", 120),
            retry_policy=step.get("retry_policy", {}),
            failure_policy=step.get("failure_policy", "stop"),
            approval_required=step.get("approval_required", False),
            evidence_required=step.get("evidence_required", False),
            artifacts=step.get("artifacts", []),
            security_classification=step.get("security_classification", "LOW"),
            max_iterations=step.get("max_iterations", 0),
        )
        for step in data.get("steps", [])
    ]
    return WorkflowDefinition(
        workflow_id=data["workflow_id"],
        version=data["version"],
        name=data["name"],
        title=data.get("title", ""),
        description=data.get("description", ""),
        purpose=data.get("purpose", ""),
        status=WorkflowStatus(data.get("status", "DRAFT")),
        category=data.get("category", ""),
        applicable_profiles=data.get("applicable_profiles", []),
        applicable_project_states=data.get("applicable_project_states", []),
        trigger_intents=data.get("trigger_intents", []),
        positive_trigger_examples=data.get("positive_trigger_examples", []),
        negative_trigger_examples=data.get("negative_trigger_examples", []),
        ambiguous_trigger_examples=data.get("ambiguous_trigger_examples", []),
        inputs=data.get("inputs", []),
        outputs=data.get("outputs", []),
        preconditions=data.get("preconditions", []),
        required_capabilities=data.get("required_capabilities", []),
        optional_capabilities=data.get("optional_capabilities", []),
        standard_dependencies=data.get("standard_dependencies", []),
        profile_dependencies=data.get("profile_dependencies", []),
        knowledge_dependencies=data.get("knowledge_dependencies", []),
        experiment_dependencies=data.get("experiment_dependencies", []),
        steps=steps,
        approval_gates=data.get("approval_gates", []),
        completion_gates=data.get("completion_gates", []),
        failure_policy=data.get("failure_policy", "stop"),
        rollback_policy=data.get("rollback_policy", []),
        evidence_requirements=data.get("evidence_requirements", []),
        security_policy=data.get("security_policy", {}),
        resource_budget=data.get("resource_budget", {}),
        context_budget=data.get("context_budget", 8000),
        portability=data.get("portability", {}),
        maintainer=data.get("maintainer", "aes"),
        introduced_in=data.get("introduced_in", ""),
        content_hash=data.get("content_hash", ""),
    )
