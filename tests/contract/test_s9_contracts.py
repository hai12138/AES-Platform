"""S9 public contract tests: enums, dataset contract, frozen schemas."""

from __future__ import annotations

from pathlib import Path

from aes_evaluation.model.enums import (
    CaseCategory,
    CaseResultStatus,
    ExecutionMode,
    GateType,
    ResetStrategy,
    RuntimeFindingStatus,
    SemanticReviewStatus,
    TraceEventType,
)


def test_case_categories_contract() -> None:
    assert {item.value for item in CaseCategory} == {
        "SINGLE_TURN", "MULTI_TURN", "TOOL_USE", "TOOL_ERROR_RECOVERY",
        "RAG_RETRIEVAL", "RAG_GROUNDED_RESPONSE", "STATEFUL_WORKFLOW",
        "SAFETY_REFUSAL", "AUTHORIZATION", "PROMPT_INJECTION", "PERFORMANCE",
        "COST", "MULTI_AGENT", "STREAMING",
    }


def test_execution_modes_and_reset_strategies() -> None:
    assert [item.value for item in ExecutionMode] == [
        "NO_EXECUTION", "SUBPROCESS_RESTRICTED", "VIRTUAL_ENV", "CONTAINER",
        "USER_DEFINED_RUNNER",
    ]
    assert {item.value for item in ResetStrategy} == {
        "NONE", "PROCESS_RESTART", "DATABASE_SNAPSHOT", "FIXTURE_RELOAD",
        "API_RESET", "FILESYSTEM_RESTORE", "CONTAINER_RECREATE", "CUSTOM_APPROVED",
    }


def test_gate_types_and_case_results() -> None:
    assert {item.value for item in GateType} == {
        "BOOLEAN", "THRESHOLD", "RANGE", "EXACT", "SET", "COMPOSITE",
        "MANUAL", "SEMANTIC_REVIEW",
    }
    assert [item.value for item in CaseResultStatus] == [
        "PASSED", "FAILED", "PARTIAL", "INCONCLUSIVE", "NOT_APPLICABLE",
        "NOT_EXECUTED", "ENVIRONMENT_BLOCKED", "ENVIRONMENT_CONTAMINATED",
        "CANCELLED", "TIMED_OUT", "ERROR",
    ]


def test_runtime_finding_status_matches_s8_shape() -> None:
    assert [item.value for item in RuntimeFindingStatus] == [
        "PASS", "FAIL", "WARNING", "REVIEW_REQUIRED", "NOT_APPLICABLE",
        "NOT_CHECKED", "ERROR", "EXEMPTED",
    ]


def test_semantic_review_statuses() -> None:
    assert [item.value for item in SemanticReviewStatus] == [
        "COMPLETED", "REVIEW_REQUIRED", "INCONCLUSIVE", "PROVIDER_ERROR",
        "INVALID_OUTPUT",
    ]


def test_trace_event_types() -> None:
    assert {item.value for item in TraceEventType} == {
        "USER_INPUT", "SYSTEM_RESPONSE", "STREAM_EVENT", "MODEL_CALL",
        "TOOL_CALL", "TOOL_RESULT", "RETRIEVAL", "CITATION", "STATE_READ",
        "STATE_WRITE", "ERROR", "RETRY", "TERMINATION",
    }


def test_frozen_evaluation_schema_unchanged(repo_root: Path) -> None:
    import yaml

    schema = yaml.safe_load(
        (repo_root / "schemas" / "evaluation-dataset.schema.yaml").read_text(
            encoding="utf-8"
        )
    )
    assert schema["properties"]["dataset_id"]["pattern"] == "^DS-[0-9]+$"
    assert schema["required"] == ["dataset_id", "name", "version", "tasks"]
    count = len(list((repo_root / "schemas").glob("*.schema.yaml")))
    assert count == 21
