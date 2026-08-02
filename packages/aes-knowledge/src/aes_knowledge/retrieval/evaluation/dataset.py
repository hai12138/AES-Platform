"""Local retrieval evaluation dataset loading (no network required)."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import yaml

from aes_knowledge.retrieval.errors import invalid_projection
from aes_knowledge.retrieval.model.types import RetrievalCase, RetrievalDataset


DATASET_ID_RE = re.compile(r"^DS-[0-9]+$")


def validate_dataset_id(dataset_id: str) -> None:
    if not DATASET_ID_RE.match(dataset_id):
        raise invalid_projection(
            f"dataset_id must match ^DS-[0-9]+$ (frozen contract), got {dataset_id!r}"
        )


def load_dataset(path: Path) -> RetrievalDataset:
    """Load a YAML retrieval dataset fixture."""
    data = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise invalid_projection("dataset file must contain a mapping")
    dataset_id = str(data.get("dataset_id", ""))
    validate_dataset_id(dataset_id)
    raw_cases = data.get("cases", [])
    if not isinstance(raw_cases, list) or not raw_cases:
        raise invalid_projection(f"dataset {dataset_id}: cases must be a non-empty list")
    cases: list[RetrievalCase] = []
    for index, raw in enumerate(raw_cases):
        if not isinstance(raw, dict):
            raise invalid_projection(f"dataset {dataset_id}: case {index} not a mapping")
        case_id = str(raw.get("case_id", f"case-{index:03d}"))
        query = str(raw.get("query", ""))
        if not query:
            raise invalid_projection(f"dataset {dataset_id}: case {case_id} has empty query")
        cases.append(
            RetrievalCase(
                case_id=case_id,
                query=query,
                query_type=str(raw.get("query_type", "")),
                language=str(raw.get("language", "")),
                filters=raw.get("filters", {}) or {},
                expected_exact_ids=list(raw.get("expected_exact_ids", []) or []),
                relevant_documents=list(raw.get("relevant_documents", []) or []),
                relevance_grades=raw.get("relevance_grades", {}) or {},
                forbidden_documents=list(raw.get("forbidden_documents", []) or []),
                expected_authority=str(raw.get("expected_authority", "")),
                expected_citations=list(raw.get("expected_citations", []) or []),
                notes=str(raw.get("notes", "")),
                source=str(raw.get("source", "")),
            )
        )
    return RetrievalDataset(
        dataset_id=dataset_id,
        name=str(data.get("name", dataset_id)),
        version=str(data.get("version", "1.0.0")),
        description=str(data.get("description", "")),
        cases=cases,
    )
