"""Workflow graph validation."""

from __future__ import annotations

from aes_workflows.capability import CapabilityRegistry
from aes_workflows.errors import workflow_invalid
from aes_workflows.model.enums import StepType
from aes_workflows.model.types import WorkflowDefinition


class WorkflowValidator:
    def __init__(self, capability_registry: CapabilityRegistry | None = None) -> None:
        self.capability_registry = capability_registry or CapabilityRegistry()

    def validate(self, workflow: WorkflowDefinition) -> list[str]:
        issues: list[str] = []
        step_ids = [step.step_id for step in workflow.steps]
        if len(step_ids) != len(set(step_ids)):
            issues.append("duplicate step ids")
        step_set = set(step_ids)
        for step in workflow.steps:
            for dep in step.depends_on:
                if dep not in step_set:
                    issues.append(f"step {step.step_id}: missing dependency {dep}")
            if step.capability and not self.capability_registry.get(step.capability):
                issues.append(f"step {step.step_id}: unknown capability {step.capability}")
            if step.step_type == StepType.BOUNDED_LOOP and step.max_iterations <= 0:
                issues.append(f"step {step.step_id}: BOUNDED_LOOP must set max_iterations")
            retry_limit = step.retry_policy.get("max_retries", 0)
            if step.retry_policy and int(retry_limit or 0) <= 0:
                issues.append(f"step {step.step_id}: retry_policy must set max_retries")
            if (
                step.step_type
                in {StepType.USER_APPROVAL, StepType.USER_INPUT, StepType.MANUAL_ACTION}
                and step.approval_required is False
                and step.step_type != StepType.USER_INPUT
            ):
                pass  # USER_APPROVAL itself is the approval
            if step.security_classification in {"HIGH", "CRITICAL"} and not step.approval_required:
                issues.append(f"step {step.step_id}: high-risk step requires approval")
        for capability in workflow.required_capabilities:
            if not self.capability_registry.get(capability):
                issues.append(f"unknown required capability {capability}")
        if not workflow.completion_gates:
            issues.append("workflow must declare completion gates")
        if not any(step.step_type == StepType.COMPLETION_GATE for step in workflow.steps):
            issues.append("workflow must contain a COMPLETION_GATE step")
        if not workflow.failure_policy:
            issues.append("failure_policy is required")
        if not workflow.rollback_policy:
            issues.append("rollback_policy is required")
        issues.extend(self._cycle_check(workflow))
        issues.extend(self._reachability(workflow))
        return issues

    @staticmethod
    def _cycle_check(workflow: WorkflowDefinition) -> list[str]:
        issues: list[str] = []
        graph = {step.step_id: set(step.depends_on) for step in workflow.steps}
        visiting: set[str] = set()
        visited: set[str] = set()

        def visit(node: str) -> None:
            if node in visiting:
                issues.append(f"dependency cycle involving {node}")
                return
            if node in visited:
                return
            visiting.add(node)
            for dep in graph.get(node, []):
                visit(dep)
            visiting.remove(node)
            visited.add(node)

        for node in graph:
            visit(node)
        return issues

    @staticmethod
    def _reachability(workflow: WorkflowDefinition) -> list[str]:
        step_set = {step.step_id for step in workflow.steps}
        gate_ids = {
            step.step_id
            for step in workflow.steps
            if step.step_type == StepType.COMPLETION_GATE
        }
        issues: list[str] = []
        for step in workflow.steps:
            if not step.depends_on and step.step_id not in gate_ids:
                continue
            if not step.depends_on:
                continue
        # Every step must eventually reach a completion gate.
        forward: dict[str, set[str]] = {step_id: set() for step_id in step_set}
        for step in workflow.steps:
            for dep in step.depends_on:
                if dep in forward:
                    forward[dep].add(step.step_id)
        for step_id in step_set:
            if step_id in gate_ids:
                continue
            step = next(item for item in workflow.steps if item.step_id == step_id)
            if step.step_type in {StepType.ROLLBACK, StepType.MANUAL_ACTION}:
                continue  # terminal failure handlers are not required to reach gates
            seen: set[str] = set()
            stack = [step_id]
            reachable_gate = False
            while stack:
                node = stack.pop()
                if node in seen:
                    continue
                seen.add(node)
                if node in gate_ids:
                    reachable_gate = True
                    break
                stack.extend(forward.get(node, []))
            if not reachable_gate:
                issues.append(f"step {step_id} cannot reach a completion gate")
        return issues


def validate_or_raise(workflow: WorkflowDefinition) -> None:
    issues = WorkflowValidator().validate(workflow)
    if issues:
        raise workflow_invalid("workflow validation failed: " + "; ".join(issues[:8]))
