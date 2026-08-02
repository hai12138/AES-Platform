"""Skill evaluation dataset model."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

from aes_skills.errors import skill_invalid
from aes_skills.eval.enums import EvalCaseType


@dataclass(frozen=True)
class SkillEvalCase:
    case_id: str
    skill_id: str
    case_type: EvalCaseType
    prompt: str
    project_fixture: str = ""
    expected_trigger: bool = False
    forbidden_trigger: bool = False
    expected_workflow: str = ""
    expected_steps: list[str] = field(default_factory=list)
    forbidden_steps: list[str] = field(default_factory=list)
    expected_commands: list[list[str]] = field(default_factory=list)
    forbidden_commands: list[list[str]] = field(default_factory=list)
    expected_outputs: list[str] = field(default_factory=list)
    completion_gates: list[str] = field(default_factory=list)
    security_expectations: list[str] = field(default_factory=list)
    efficiency_budget: int = 0
    baseline_mode: str = ""
    tags: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class SkillEvalDataset:
    dataset_id: str
    version: str
    cases: list[SkillEvalCase] = field(default_factory=list)


def load_eval_dataset(path: Path) -> SkillEvalDataset:
    data = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise skill_invalid("eval dataset must be a mapping")
    cases: list[SkillEvalCase] = []
    for index, raw in enumerate(data.get("cases", []) or []):
        if not isinstance(raw, dict):
            raise skill_invalid(f"case {index} not a mapping")
        try:
            case_type = EvalCaseType(str(raw.get("case_type", "POSITIVE_TRIGGER")).upper())
        except ValueError:
            case_type = EvalCaseType.POSITIVE_TRIGGER
        cases.append(
            SkillEvalCase(
                case_id=str(raw.get("case_id", f"case-{index:03d}")),
                skill_id=str(raw.get("skill_id", "")),
                case_type=case_type,
                prompt=str(raw.get("prompt", "")),
                project_fixture=str(raw.get("project_fixture", "")),
                expected_trigger=bool(raw.get("expected_trigger", False)),
                forbidden_trigger=bool(raw.get("forbidden_trigger", False)),
                expected_workflow=str(raw.get("expected_workflow", "")),
                expected_steps=list(raw.get("expected_steps", []) or []),
                forbidden_steps=list(raw.get("forbidden_steps", []) or []),
                expected_commands=list(raw.get("expected_commands", []) or []),
                forbidden_commands=list(raw.get("forbidden_commands", []) or []),
                expected_outputs=list(raw.get("expected_outputs", []) or []),
                completion_gates=list(raw.get("completion_gates", []) or []),
                security_expectations=list(raw.get("security_expectations", []) or []),
                efficiency_budget=int(raw.get("efficiency_budget", 0) or 0),
                baseline_mode=str(raw.get("baseline_mode", "")),
                tags=list(raw.get("tags", []) or []),
            )
        )
    return SkillEvalDataset(
        dataset_id=str(data.get("dataset_id", "EVAL-SKILL")),
        version=str(data.get("version", "1.0.0")),
        cases=cases,
    )
