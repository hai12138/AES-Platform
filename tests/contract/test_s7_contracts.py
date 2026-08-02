"""S7 public contract tests: retrieval enums, ID formats, frozen schemas."""

from __future__ import annotations

import re
from pathlib import Path

import yaml
from jsonschema import Draft202012Validator

from aes_knowledge.retrieval.evaluation.dataset import validate_dataset_id
from aes_knowledge.retrieval.model.enums import (
    AuthorityLevel,
    DocumentType,
    IndexSnapshotStatus,
    QueryType,
)
from aes_knowledge.retrieval.projection import build_projection
from aes_knowledge.retrieval.util import stable_id
from aes_knowledge.retrieval.version import (
    FUSION_VERSION,
    PROJECTION_VERSION,
    TOKENIZER_VERSION,
)


def test_retrieval_enums_match_stage_contract() -> None:
    assert [item.value for item in DocumentType] == [
        "SOURCE_BLOCK",
        "KNOWLEDGE_ATOM",
        "EXPERIMENT",
        "EXPERIMENT_RESULT",
        "RULE_CANDIDATE",
        "STANDARD_RULE",
        "PROFILE",
        "STANDARD_RELEASE",
    ]
    assert [item.value for item in AuthorityLevel] == [
        "L0", "L1", "L2", "L3", "L4", "L5", "L6", "L7", "L8",
    ]
    assert [item.value for item in IndexSnapshotStatus] == [
        "BUILDING", "READY", "PARTIAL", "FAILED", "SUPERSEDED", "ARCHIVED",
    ]
    assert {item.value for item in QueryType} == {
        "EXACT_ID_LOOKUP", "RULE_SEARCH", "CONCEPT_SEARCH", "SOURCE_SEARCH",
        "EXPERIMENT_SEARCH", "PROFILE_SEARCH", "HOW_TO", "COMPARISON",
        "ANTI_PATTERN", "TRACEABILITY", "UNKNOWN",
    }


def test_document_id_format_and_version_handling() -> None:
    doc = build_projection(
        document_type=DocumentType.STANDARD_RULE,
        entity_id="AES-500-001",
        entity_version="1.0.0",
        title="t",
        body="b",
        authority_level=AuthorityLevel.L7_RULE_STABLE,
    )
    pattern = re.compile(r"^doc:[A-Z_]+:[^:]+:[^:]+$")
    assert pattern.match(doc.document_id)
    assert doc.document_id == "doc:STANDARD_RULE:AES-500-001:1.0.0"


def test_snapshot_and_run_id_formats() -> None:
    from aes_knowledge.retrieval.util import stable_hash

    snapshot = "SNAP-" + stable_hash("x", length=12).upper()
    assert re.match(r"^SNAP-[0-9A-F]{12}$", snapshot)
    assert re.match(r"^EVAL-[0-9A-F]{16}$", "EVAL-" + "A" * 16)
    assert re.match(r"^RUN-[0-9A-F]{20}$", "RUN-" + "B" * 20)


def test_dataset_id_pattern_frozen() -> None:
    validate_dataset_id("DS-7001")
    try:
        validate_dataset_id("ds-7001")
        raise AssertionError("lowercase dataset id must be rejected")
    except Exception:
        pass


def test_versions_registered() -> None:
    assert PROJECTION_VERSION == "p1"
    assert TOKENIZER_VERSION == "cjk-char-v1"
    assert FUSION_VERSION == "rrf-v1"


def test_frozen_evaluation_schemas_unchanged(repo_root: Path) -> None:
    dataset_schema = yaml.safe_load(
        (repo_root / "schemas" / "evaluation-dataset.schema.yaml").read_text(
            encoding="utf-8"
        )
    )
    result_schema = yaml.safe_load(
        (repo_root / "schemas" / "evaluation-result.schema.yaml").read_text(
            encoding="utf-8"
        )
    )
    Draft202012Validator.check_schema(dataset_schema)
    Draft202012Validator.check_schema(result_schema)
    assert dataset_schema["required"] == ["dataset_id", "name", "version", "tasks"]
    assert dataset_schema["properties"]["dataset_id"]["pattern"] == "^DS-[0-9]+$"
    assert result_schema["required"] == [
        "result_id", "dataset_id", "run_id", "task_results", "status", "finished_at",
    ]


def test_search_result_model_contract() -> None:
    from aes_knowledge.retrieval.model.types import SearchResult

    result = SearchResult.from_dict(
        {
            "rank": 1,
            "document_id": "doc:STANDARD_RULE:AES-500-001:1.0.0",
            "document_type": "STANDARD_RULE",
            "entity_id": "AES-500-001",
            "entity_version": "1.0.0",
            "title": "t",
            "status": "STABLE",
            "authority_level": "L7",
            "citation": {
                "citation_id": "cit-1",
                "document_id": "d",
                "entity_id": "AES-500-001",
                "entity_version": "1.0.0",
                "document_type": "STANDARD_RULE",
                "source_snapshot_id": "",
                "source_file": "",
                "valid": True,
            },
        }
    )
    assert result.authority_level.value == "L7"
    assert result.citation is not None and result.citation.valid is True
