"""MCP Prompt templates (S11 §12)."""

from __future__ import annotations

from typing import Any, Callable

from aes_mcp.errors import InvalidInputError
from aes_mcp.model import PromptSpec


def _require(args: dict[str, Any], key: str) -> str:
    value = args.get(key)
    if not isinstance(value, str) or not value.strip():
        raise InvalidInputError(f"prompt argument {key!r} is required")
    return value


def _audit_project(args: dict[str, Any]) -> str:
    root = _require(args, "project_path")
    return (
        f"Run the AES project audit workflow for {root} using the locked standard. "
        "Inspect the project, resolve its profiles, run the static audit, then produce "
        "a Combined Assurance report. Do not modify any project code."
    )


def _explain_rule(args: dict[str, Any]) -> str:
    rule_id = _require(args, "rule_id")
    return (
        f"Explain standard rule {rule_id}: its requirement, rationale, verification, "
        "risk and remediation. Cite the rule version and any supporting knowledge atoms."
    )


def _review_security(args: dict[str, Any]) -> str:
    root = _require(args, "project_path")
    return (
        f"Perform the AES security review workflow for {root}: check secrets handling, "
        "path safety, prompt-injection boundaries, approval gates and sandbox rules. "
        "Distinguish REVIEW_REQUIRED from MUST FAIL. Do not modify code."
    )


def _plan_evaluation(args: dict[str, Any]) -> str:
    root = _require(args, "project_path")
    return (
        f"Plan a runtime evaluation for {root} following the S9 runtime evaluation "
        "workflow: build the Execution Plan, request approval, and list the scenarios. "
        "Do not execute until approved."
    )


def _release_gate(args: dict[str, Any]) -> str:
    return (
        "Run the AES release gate: resolve the locked standard, run the static audit and "
        "applicable runtime evaluations, check MUST findings, security failures, coverage "
        "and unexecuted cases. Output ALLOW, BLOCK or REVIEW_REQUIRED. Never let a total "
        "score override a blocking finding."
    )


def _reproduce_experiment(args: dict[str, Any]) -> str:
    experiment_id = _require(args, "experiment_id")
    return (
        f"Reproduce experiment {experiment_id} through the S5 harness: check registration "
        "and license, show the execution plan, request approval, run the harness, and judge "
        "by its gates. Never treat exit code 0 as a pass."
    )


def _trace_standard(args: dict[str, Any]) -> str:
    rule_id = _require(args, "rule_id")
    return (
        f"Trace standard rule {rule_id} back through profiles, knowledge atoms and book "
        "source blocks. Show the evidence path with source identifiers."
    )


PROMPT_RENDERERS: dict[str, Callable[[dict[str, Any]], str]] = {
    "aes-audit-project": _audit_project,
    "aes-explain-rule": _explain_rule,
    "aes-review-security": _review_security,
    "aes-plan-evaluation": _plan_evaluation,
    "aes-release-gate": _release_gate,
    "aes-reproduce-experiment": _reproduce_experiment,
    "aes-trace-standard": _trace_standard,
}

PROMPT_SPECS: list[PromptSpec] = [
    PromptSpec("aes-audit-project", "Audit a project", "Run the AES project audit workflow", {"project_path": "path to the project root"}, workflow_ref="WF-AES-AUDIT-PROJECT"),
    PromptSpec("aes-explain-rule", "Explain a rule", "Explain one standard rule with citations", {"rule_id": "rule identifier"}),
    PromptSpec("aes-review-security", "Security review", "Run the security review workflow", {"project_path": "path to the project root"}, workflow_ref="WF-AES-REVIEW-SECURITY"),
    PromptSpec("aes-plan-evaluation", "Plan an evaluation", "Plan an S9 runtime evaluation", {"project_path": "path to the project root"}, workflow_ref="WF-AES-BOOTSTRAP-EVALUATION"),
    PromptSpec("aes-release-gate", "Release gate", "Run the release gate and output ALLOW/BLOCK/REVIEW_REQUIRED", {}, workflow_ref="WF-AES-RELEASE-GATE"),
    PromptSpec("aes-reproduce-experiment", "Reproduce an experiment", "Reproduce an experiment via the S5 harness", {"experiment_id": "experiment identifier"}),
    PromptSpec("aes-trace-standard", "Trace a standard", "Trace a rule to its knowledge and source evidence", {"rule_id": "rule identifier"}),
]


class PromptRegistry:
    def __init__(self) -> None:
        self.specs = {spec.prompt_id: spec for spec in PROMPT_SPECS}

    def list(self) -> list[dict[str, Any]]:
        return [
            {
                "prompt_id": spec.prompt_id,
                "title": spec.title,
                "description": spec.description,
                "arguments": spec.arguments,
                "workflow_ref": spec.workflow_ref,
            }
            for spec in self.specs.values()
        ]

    def render(self, prompt_id: str, arguments: dict[str, Any]) -> dict[str, Any]:
        spec = self.specs.get(prompt_id)
        if spec is None:
            from aes_mcp.errors import NotFoundError

            raise NotFoundError(f"unknown prompt {prompt_id}")
        if not isinstance(arguments, dict):
            raise InvalidInputError("prompt arguments must be an object")
        renderer = PROMPT_RENDERERS[prompt_id]
        text = renderer(dict(arguments))
        return {
            "prompt_id": prompt_id,
            "description": spec.description,
            "messages": [{"role": "user", "content": {"type": "text", "text": text}}],
            "workflow_ref": spec.workflow_ref,
        }
