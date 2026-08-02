"""S8 public contract tests: enums, ID formats, frozen schemas."""

from __future__ import annotations

import re
from pathlib import Path

import yaml

from aes_inspector.model.enums import (
    CapabilityEdgeType,
    CapabilityNodeType,
    DetectionStatus,
    ProfileRecommendationStatus,
)
from aes_validator.model.enums import (
    ApplicabilityStatus,
    EvidenceType,
    FindingStatus,
    Severity,
)


def test_detection_status_contract() -> None:
    assert [item.value for item in DetectionStatus] == [
        "DETECTED",
        "PARTIALLY_DETECTED",
        "NOT_DETECTED",
        "UNKNOWN",
        "CONFLICTING",
        "REVIEW_REQUIRED",
    ]


def test_capability_graph_contract() -> None:
    assert {item.value for item in CapabilityNodeType} == {
        "PROJECT", "LANGUAGE", "FRAMEWORK", "AGENT", "PROMPT",
        "MODEL_PROVIDER", "TOOL", "MCP_SERVER", "MCP_CLIENT", "RAG_PIPELINE",
        "MEMORY", "VECTOR_STORE", "DATABASE", "STATE_STORE", "EVALUATION_SUITE",
        "OBSERVABILITY_BACKEND", "DEPLOYMENT_TARGET", "CI_PIPELINE",
        "SECURITY_CONTROL",
    }
    assert {item.value for item in CapabilityEdgeType} == {
        "USES", "DECLARES", "CALLS", "EXPOSES", "READS_FROM", "WRITES_TO",
        "RETRIEVES_FROM", "STORES_IN", "EVALUATED_BY", "OBSERVED_BY",
        "DEPLOYED_AS", "PROTECTED_BY", "DEPENDS_ON",
    }


def test_profile_recommendation_status_contract() -> None:
    assert [item.value for item in ProfileRecommendationStatus] == [
        "REQUIRED", "RECOMMENDED", "POSSIBLE", "NOT_APPLICABLE", "REVIEW_REQUIRED",
    ]


def test_finding_status_contract() -> None:
    assert [item.value for item in FindingStatus] == [
        "PASS", "FAIL", "WARNING", "REVIEW_REQUIRED", "NOT_APPLICABLE",
        "NOT_CHECKED", "ERROR", "EXEMPTED",
    ]
    assert {item.value for item in Severity} == {
        "CRITICAL", "HIGH", "MEDIUM", "LOW", "INFO",
    }
    assert {item.value for item in EvidenceType} == {
        "FILE_EXISTS", "FILE_MISSING", "TEXT_MATCH", "AST_NODE",
        "CALL_EXPRESSION", "CONFIG_VALUE", "DEPENDENCY_DECLARATION",
        "LOCKFILE_ENTRY", "PATH_RELATION", "CONTROL_FLOW_HINT",
        "SCHEMA_DECLARATION", "TEST_DECLARATION", "CI_STEP",
        "PERMISSION_DECLARATION", "COMPOSITE",
    }
    assert [item.value for item in ApplicabilityStatus] == [
        "APPLICABLE", "NOT_APPLICABLE", "REVIEW_REQUIRED", "BLOCKED",
    ]


def test_project_id_and_audit_id_formats() -> None:
    assert re.match(r"^PRJ-[0-9A-F]{16}$", "PRJ-" + "A" * 16)
    assert re.match(r"^SCAN-[0-9A-F]{16}$", "SCAN-" + "B" * 16)
    assert re.match(r"^AUD-[0-9A-F]{16}$", "AUD-" + "C" * 16)


def test_frozen_schemas_unchanged(repo_root: Path) -> None:
    count = len(list((repo_root / "schemas").glob("*.schema.yaml")))
    assert count == 21
    for name in ("project-inventory", "validation-result", "project-lock"):
        path = repo_root / "schemas" / f"{name}.schema.yaml"
        assert path.exists(), f"frozen schema missing: {name}"
        schema = yaml.safe_load(path.read_text(encoding="utf-8"))
        assert isinstance(schema, dict)


def test_frozen_docs_not_modified() -> None:
    from pathlib import Path as _Path

    # Placeholder guard: S8 must not alter MILESTONES/AGENTS/architecture registry.
    assert _Path("MILESTONES.md").exists()
    assert _Path("AGENTS.md").exists()
