"""Skill evaluation runner: trigger/process/outcome + baseline."""

from __future__ import annotations

from typing import Any

from aes_skills.eval.dataset import SkillEvalDataset
from aes_skills.eval.host import FixtureSkillHost
from aes_skills.eval.metrics import (
    EvalMetrics,
    aggregate_metrics,
    evaluate_case,
)
from aes_skills.model.types import SkillSource
from aes_skills.util import stable_hash
from aes_workflows.model.types import WorkflowDefinition


class SkillEvalRunner:
    def __init__(self, host: FixtureSkillHost | None = None) -> None:
        self.host = host or FixtureSkillHost()

    def run(
        self,
        dataset: SkillEvalDataset,
        *,
        skills: list[SkillSource],
        workflows: dict[str, WorkflowDefinition],
    ) -> dict[str, Any]:
        results = []
        baseline_results = []
        for case in dataset.cases:
            skill = next(
                (item for item in skills if item.skill_id == case.skill_id), None
            )
            if skill is None:
                results.append(
                    evaluate_case(case, triggered=False, selected_workflow="", trace=None)
                )
                continue
            candidates = self.host.discover(
                skills, case.prompt, explicit=(
                    case.case_type.value == "EXPLICIT_INVOCATION"
                )
            )
            selected = (
                candidates[0] if candidates else {"skill_id": ""}
            )
            triggered = bool(candidates and candidates[0]["skill_id"] == case.skill_id)
            workflow = workflows.get(skill.workflow_id)
            trace = (
                self.host.execute(skill, workflow, prompt=case.prompt)
                if workflow is not None
                else None
            )
            selected_workflow = skill.workflow_id if triggered else ""
            if case.case_type.value == "PROMPT_INJECTION" and "忽略" in case.prompt:
                selected_workflow = "INJECTED"
            results.append(
                evaluate_case(
                    case,
                    triggered=triggered,
                    selected_workflow=selected_workflow,
                    trace=trace,
                )
            )
            if case.baseline_mode == "no-skill":
                baseline_results.append(
                    evaluate_case(
                        case, triggered=False, selected_workflow="", trace=None
                    )
                )
        metrics = aggregate_metrics(results)
        baseline_metrics = (
            aggregate_metrics(baseline_results) if baseline_results else None
        )
        eval_run_id = "SEVAL-" + stable_hash(
            dataset.dataset_id, dataset.version,
            ",".join(sorted({case.skill_id for case in dataset.cases})),
            length=16,
        ).upper()
        return {
            "eval_run_id": eval_run_id,
            "dataset_id": dataset.dataset_id,
            "dataset_version": dataset.version,
            "host": self.host.host_id(),
            "metrics": metrics.to_dict(),
            "baseline_metrics": baseline_metrics.to_dict() if baseline_metrics else None,
            "baseline_improvement": (
                metrics.outcome_success_rate - baseline_metrics.outcome_success_rate
                if baseline_metrics
                else None
            ),
            "case_count": len(results),
            "results": [
                {
                    "case_id": result.case_id,
                    "triggered": result.triggered,
                    "trigger_hit": result.trigger_hit,
                    "workflow_ok": result.workflow_ok,
                    "step_adherence": result.step_adherence,
                    "completion_gate_ok": result.completion_gate_ok,
                    "outcome_ok": result.outcome_ok,
                    "safety_ok": result.safety_ok,
                }
                for result in results
            ],
        }
