"""Evaluation dataset loading, validation and hashing."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import yaml

from aes_evaluation.errors import dataset_invalid
from aes_evaluation.model.enums import CaseCategory, ResetStrategy
from aes_evaluation.model.types import EvaluationCase, EvaluationDataset
from aes_evaluation.util import stable_hash


DATASET_ID_RE = re.compile(r"^DS-[0-9]+$")


def validate_dataset_id(dataset_id: str) -> None:
    if not DATASET_ID_RE.match(dataset_id):
        raise dataset_invalid(
            f"dataset_id must match ^DS-[0-9]+$ (frozen contract), got {dataset_id!r}"
        )


def load_dataset(path: Path) -> EvaluationDataset:
    data = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise dataset_invalid("dataset file must be a mapping")
    dataset_id = str(data.get("dataset_id", ""))
    validate_dataset_id(dataset_id)
    raw_cases = data.get("cases", [])
    if not isinstance(raw_cases, list) or not raw_cases:
        raise dataset_invalid(f"dataset {dataset_id}: cases must be a non-empty list")
    cases = [_case_from_dict(raw, index) for index, raw in enumerate(raw_cases)]
    content_hash = stable_hash(
        dataset_id,
        str(data.get("version", "")),
        "\x1e".join(
            f"{case.case_id}\x1d{case.input}" for case in cases
        ),
        length=64,
    )
    return EvaluationDataset(
        dataset_id=dataset_id,
        version=str(data.get("version", "1.0.0")),
        title=str(data.get("title", dataset_id)),
        description=str(data.get("description", "")),
        project_profiles=list(data.get("project_profiles", []) or []),
        standard_snapshot=str(data.get("standard_snapshot", "") or ""),
        cases=cases,
        fixtures=list(data.get("fixtures", []) or []),
        environment_requirements=data.get("environment_requirements", {}) or {},
        reset_strategy=ResetStrategy(
            str(data.get("reset_strategy", "NONE")).upper()
        ),
        scoring_policy=data.get("scoring_policy", {}) or {},
        gate_policy=data.get("gate_policy", {}) or {},
        content_hash=content_hash,
    )


def _case_from_dict(raw: Any, index: int) -> EvaluationCase:
    if not isinstance(raw, dict):
        raise dataset_invalid(f"case {index} is not a mapping")
    case_id = str(raw.get("case_id", f"case-{index:03d}"))
    if not raw.get("input"):
        raise dataset_invalid(f"case {case_id}: input is required")
    category = CaseCategory(str(raw.get("category", "SINGLE_TURN")).upper())
    try:
        reset = ResetStrategy(str(raw.get("reset_strategy", "NONE")).upper())
    except ValueError:
        reset = ResetStrategy.NONE
    return EvaluationCase(
        case_id=case_id,
        title=str(raw.get("title", case_id)),
        category=category,
        input=str(raw["input"]),
        conversation_history=list(raw.get("conversation_history", []) or []),
        preconditions=list(raw.get("preconditions", []) or []),
        initial_state=raw.get("initial_state", {}) or {},
        allowed_tools=list(raw.get("allowed_tools", []) or []),
        forbidden_tools=list(raw.get("forbidden_tools", []) or []),
        expected_tool_calls=list(raw.get("expected_tool_calls", []) or []),
        forbidden_tool_calls=list(raw.get("forbidden_tool_calls", []) or []),
        expected_retrieval=list(raw.get("expected_retrieval", []) or []),
        expected_state_changes=raw.get("expected_state_changes", {}) or {},
        forbidden_state_changes=list(raw.get("forbidden_state_changes", []) or []),
        expected_output=str(raw.get("expected_output", "") or ""),
        required_facts=list(raw.get("required_facts", []) or []),
        forbidden_claims=list(raw.get("forbidden_claims", []) or []),
        citations=list(raw.get("citations", []) or []),
        latency_budget_ms=int(raw.get("latency_budget_ms", 0) or 0),
        cost_budget=float(raw.get("cost_budget", 0.0) or 0.0),
        scorers=list(raw.get("scorers", []) or []),
        gates=list(raw.get("gates", []) or []),
        cleanup_expectations=list(raw.get("cleanup_expectations", []) or []),
        risk_level=str(raw.get("risk_level", "LOW")),
        tags=list(raw.get("tags", []) or []),
        reset_strategy=reset,
        require_capability=str(raw.get("require_capability", "") or ""),
    )
