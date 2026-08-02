"""S6 public contract tests: ADR-0005 schemas, enums, evidence registry."""

from __future__ import annotations

import re
from pathlib import Path

import yaml
from jsonschema import Draft202012Validator

from aes_knowledge.evidence.graph import ALLOWED_COMBOS
from aes_knowledge.model import EvidenceEdgeType, EvidenceNodeType
from aes_standards.compiler import candidate_id_for
from aes_standards.evidence import STANDARDS_EDGE_COMBOS
from aes_standards.model.enums import (
    ChangeKind,
    ConflictType,
    DependencyType,
    EvidenceLevel,
    ExceptionStatus,
    RuleLevel,
    RuleStatus,
    VerificationType,
)


def test_standards_enums_match_contract() -> None:
    assert [item.value for item in EvidenceLevel] == ["E0", "E1", "E2", "E3", "E4"]
    assert [item.value for item in RuleLevel] == [
        "MUST", "MUST_NOT", "SHOULD", "SHOULD_NOT", "MAY",
    ]
    assert [item.value for item in RuleStatus] == [
        "DRAFT", "PROPOSED", "EXPERIMENTAL", "STABLE", "DEPRECATED", "REMOVED",
    ]
    assert [item.value for item in VerificationType] == [
        "STATIC", "RUNTIME", "SEMANTIC", "MANUAL", "COMPOSITE", "NOT_AUTOMATABLE",
    ]
    assert [item.value for item in DependencyType] == [
        "REQUIRES", "RECOMMENDS", "MUTUALLY_REQUIRES", "SUPERSEDES",
        "REFINES", "CONFLICTS_WITH", "EXCLUDES",
    ]
    assert [item.value for item in ConflictType] == [
        "DIRECT_CONTRADICTION", "OVERLAPPING_SCOPE", "INCOMPATIBLE_PARAMETERS",
        "PROFILE_CONFLICT", "VERSION_CONFLICT", "EVIDENCE_CONFLICT",
        "IMPLEMENTATION_CONFLICT",
    ]
    assert [item.value for item in ExceptionStatus] == [
        "REQUESTED", "APPROVED", "REJECTED", "EXPIRED", "REVOKED", "SUPERSEDED",
    ]
    assert [item.value for item in ChangeKind] == [
        "ADDED", "MODIFIED_NON_BREAKING", "MODIFIED_BREAKING", "DEPRECATED",
        "REMOVED", "REPLACED", "SPLIT", "MERGED", "LEVEL_CHANGED",
        "SCOPE_CHANGED", "PARAMETER_CHANGED",
    ]


def test_rule_id_and_candidate_id_patterns() -> None:
    rule_pattern = re.compile(r"^AES-[0-9]{3,4}-[0-9]{3}$")
    candidate_pattern = re.compile(r"^CAND-[0-9]+$")
    assert rule_pattern.match("AES-600-001")
    assert not rule_pattern.match("AES-TOOL-001")
    assert candidate_pattern.match(candidate_id_for("stable-key"))
    assert candidate_id_for("stable-key") == candidate_id_for("stable-key")


def test_adr_0005_schema_extensions(repo_root: Path) -> None:
    rule_schema = yaml.safe_load(
        (repo_root / "schemas" / "standard-rule.schema.yaml").read_text(encoding="utf-8")
    )
    Draft202012Validator.check_schema(rule_schema)
    provenance = rule_schema["properties"]["provenance"]["properties"]
    assert provenance["source_blocks"]["minItems"] == 0
    assert "author_type" in provenance
    assert "creation_reason" in provenance
    assert "evidence_gaps" in provenance
    assert "verification" in rule_schema["properties"]
    assert "superseded_by" in rule_schema["properties"]

    candidate_schema = yaml.safe_load(
        (repo_root / "schemas" / "rule-candidate.schema.yaml").read_text(encoding="utf-8")
    )
    Draft202012Validator.check_schema(candidate_schema)
    assert candidate_schema["properties"]["source_knowledge"]["minItems"] == 0
    for field in (
        "version", "proposed_status", "verification_spec", "evidence_assessment",
        "generation_method", "compiler_id", "compiler_version", "confidence",
    ):
        assert field in candidate_schema["properties"]


def test_evidence_vocabulary_includes_adr_0005() -> None:
    nodes = {node.value for node in EvidenceNodeType}
    edges = {edge.value for edge in EvidenceEdgeType}
    for node in (
        "StandardRuleVersion", "StandardRelease", "StandardSnapshot",
        "Exception", "GovernanceReview",
    ):
        assert node in nodes
    for edge in (
        "PROPOSES", "PROMOTED_TO", "INCLUDED_IN", "REQUIRES",
        "CONFLICTS_WITH", "EXEMPTED_BY", "RELEASED_IN",
    ):
        assert edge in edges


def test_evidence_edges_registry_matches_dual_constraints(repo_root: Path) -> None:
    registry = yaml.safe_load(
        (repo_root / "registry" / "architecture" / "evidence-edges.yaml").read_text(
            encoding="utf-8"
        )
    )
    node_values = {node.value for node in EvidenceNodeType}
    edge_values = {edge.value for edge in EvidenceEdgeType}
    registry_combos: set[tuple[str, str, str]] = set()
    for combo in registry["edges"]:
        assert combo["from"] in node_values
        assert combo["edge"] in edge_values
        assert combo["to"] in node_values
        registry_combos.add((combo["from"], combo["edge"], combo["to"]))
    for (from_type, edge_type), targets in STANDARDS_EDGE_COMBOS.items():
        for to_type in targets:
            assert (from_type, edge_type, to_type) in registry_combos
    for from_type, edge_type, to_type in registry_combos:
        allowed = ALLOWED_COMBOS.get(
            (EvidenceNodeType(from_type), EvidenceEdgeType(edge_type))
        )
        assert allowed is not None, f"knowledge graph missing {from_type}-{edge_type}->{to_type}"
        assert EvidenceNodeType(to_type) in allowed


def test_initial_standards_content_parse(repo_root: Path) -> None:
    profiles_dir = repo_root / "standards" / "profiles"
    rules_dir = repo_root / "standards" / "rules"
    profile_files = sorted(profiles_dir.glob("*.yaml"))
    rule_files = sorted(rules_dir.glob("*.yaml"))
    assert len(profile_files) == 10
    assert len(rule_files) == 8
    for path in profile_files:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
        assert data["profile_id"]
        Draft202012Validator(
            yaml.safe_load(
                (repo_root / "schemas" / "profile.schema.yaml").read_text(encoding="utf-8")
            )
        ).validate(data)
    for path in rule_files:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
        Draft202012Validator(
            yaml.safe_load(
                (repo_root / "schemas" / "standard-rule.schema.yaml").read_text(
                    encoding="utf-8"
                )
            )
        ).validate(data)
    domains = yaml.safe_load(
        (repo_root / "standards" / "domains.yaml").read_text(encoding="utf-8")
    )
    assert len(domains["domains"]) == 14
