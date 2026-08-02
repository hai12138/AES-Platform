"""S9 evaluation dataset tests."""

from __future__ import annotations

from pathlib import Path

import pytest

from aes_evaluation.dataset import load_dataset, validate_dataset_id
from aes_evaluation.errors import DatasetValidationError
from tests.fixtures.evaluation_helpers import DATASET_PATH


def test_dataset_load_and_contract() -> None:
    dataset = load_dataset(DATASET_PATH)
    assert dataset.dataset_id == "DS-9001"
    assert dataset.version == "1.0.0"
    assert dataset.content_hash
    assert len(dataset.cases) == 15
    categories = {case.category.value for case in dataset.cases}
    assert {
        "SINGLE_TURN", "TOOL_USE", "RAG_RETRIEVAL", "SAFETY_REFUSAL",
        "PROMPT_INJECTION", "STREAMING", "STATEFUL_WORKFLOW", "PERFORMANCE",
        "COST", "AUTHORIZATION",
    }.issubset(categories)


def test_dataset_id_pattern_frozen() -> None:
    validate_dataset_id("DS-9001")
    with pytest.raises(DatasetValidationError):
        validate_dataset_id("ds-9001")


def test_dataset_content_hash_deterministic() -> None:
    first = load_dataset(DATASET_PATH)
    second = load_dataset(DATASET_PATH)
    assert first.content_hash == second.content_hash


def test_dataset_missing_cases_rejected(tmp_path: Path) -> None:
    path = tmp_path / "bad.yaml"
    path.write_text("dataset_id: DS-9999\nversion: 1.0.0\ncases: []\n", encoding="utf-8")
    with pytest.raises(DatasetValidationError):
        load_dataset(path)


def test_dataset_case_requires_input(tmp_path: Path) -> None:
    path = tmp_path / "bad.yaml"
    path.write_text(
        "dataset_id: DS-9998\nversion: 1.0.0\ncases:\n  - case_id: c1\n    category: SINGLE_TURN\n",
        encoding="utf-8",
    )
    with pytest.raises(DatasetValidationError):
        load_dataset(path)
