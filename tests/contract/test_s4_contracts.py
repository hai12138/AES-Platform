"""S4 public contract tests: ADR-0003 schema, enums, registry, graph vocab."""

from __future__ import annotations

import re
from pathlib import Path

import yaml
from jsonschema import Draft202012Validator

from aes_knowledge.model import (
    EvidenceEdgeType,
    EvidenceNodeType,
    GenerationMethod,
    KnowledgeType,
    ReviewStatus,
)
from aes_knowledge.version import CONTEXT_VERSION, EXTRACTOR_VERSION, PROMPT_VERSION


def test_knowledge_types_match_frozen_enum() -> None:
    values = [knowledge.value for knowledge in KnowledgeType]
    assert values == [
        "Concept", "Principle", "Pattern", "AntiPattern", "DecisionGuide",
        "Procedure", "Checklist", "Metric", "Constraint", "FailureMode",
        "ExperimentClaim", "EvidenceClaim", "OpenQuestion",
    ]


def test_generation_method_and_review_status_contract() -> None:
    assert [m.value for m in GenerationMethod] == ["DETERMINISTIC", "MODEL_ASSISTED", "MANUAL"]
    assert [s.value for s in ReviewStatus] == [
        "GENERATED", "REVIEW_REQUIRED", "ACCEPTED", "REJECTED", "SUPERSEDED", "ARCHIVED",
    ]


def test_evidence_vocabulary_includes_frozen_and_extended() -> None:
    nodes = {node.value for node in EvidenceNodeType}
    edges = {edge.value for edge in EvidenceEdgeType}
    for frozen_node in (
        "SourceSnapshot", "SourceFile", "SourceBlock", "KnowledgeAtom",
        "Experiment", "ExperimentRun", "EvidenceArtifact", "RuleCandidate",
        "StandardRule", "Profile", "ValidatorCheck", "Workflow", "Skill",
        "ProjectFinding", "MigrationAction",
    ):
        assert frozen_node in nodes
    for extended_node in (
        "CompileRun", "AtomizationRun", "ReviewDecision",
        "ExperimentDeclaration", "ExternalReference",
    ):
        assert extended_node in nodes
    for frozen_edge in (
        "CONTAINS", "DERIVED_FROM", "SUPPORTS", "CONTRADICTS", "VERIFIES",
        "PARTIALLY_VERIFIES", "INVALIDATES", "IMPLEMENTS", "USED_BY",
        "APPLIES_TO", "VIOLATES", "REMEDIATED_BY", "SUPERSEDES",
    ):
        assert frozen_edge in edges
    for extended_edge in (
        "COMPILED_FROM", "REFINES", "DUPLICATES", "RELATED_TO",
        "DECLARES_EXPERIMENT", "REFERENCES_EXTERNAL", "REVIEWED_AS",
    ):
        assert extended_edge in edges


def test_adr_0003_schema_extension_valid(repo_root: Path) -> None:
    schema = yaml.safe_load(
        (repo_root / "schemas" / "knowledge-atom.schema.yaml").read_text(encoding="utf-8")
    )
    Draft202012Validator.check_schema(schema)
    assert "ARCHIVED" in schema["properties"]["review_status"]["enum"]
    for field in (
        "review_reason", "supersedes", "source_compile_run", "extractor_id",
        "extractor_version", "model_name", "prompt_id", "created_at", "updated_at",
    ):
        assert field in schema["properties"]


def test_knowledge_id_pattern_contract() -> None:
    pattern = re.compile(r"^KA-([a-z0-9]+-)*[a-z0-9]+$")
    assert pattern.match("KA-ai-agent-book-abc123")


def test_evidence_registry_exists_and_is_consistent(repo_root: Path) -> None:
    registry = yaml.safe_load(
        (repo_root / "registry" / "architecture" / "evidence-edges.yaml").read_text(
            encoding="utf-8"
        )
    )
    edges = registry["edges"]
    assert edges
    node_values = {node.value for node in EvidenceNodeType}
    edge_values = {edge.value for edge in EvidenceEdgeType}
    for combo in edges:
        assert combo["from"] in node_values
        assert combo["edge"] in edge_values
        assert combo["to"] in node_values


def test_versions_are_stable() -> None:
    assert EXTRACTOR_VERSION == "0.1.0"
    assert CONTEXT_VERSION == "1"
    assert PROMPT_VERSION == "1"
