"""S5 public contract tests: ADR-0004 schemas, enums, evidence registry."""

from __future__ import annotations

import re
from pathlib import Path

import yaml
from jsonschema import Draft202012Validator

from aes_experiments.evidence import EXPERIMENT_EDGE_COMBOS
from aes_experiments.model.enums import (
    ArtifactType,
    ExperimentType,
    GateType,
    PreparationStatus,
    RegistryStatus,
    ResultStatus,
    RiskLevel,
    RunStatus,
)
from aes_knowledge.evidence.graph import ALLOWED_COMBOS
from aes_knowledge.model import EvidenceEdgeType, EvidenceNodeType


def test_s5_enums_match_contract() -> None:
    assert [item.value for item in ExperimentType] == [
        "READING_ONLY", "STATIC_ANALYSIS", "DETERMINISTIC_UNIT",
        "DETERMINISTIC_INTEGRATION", "MODEL_ASSISTED", "TOOL_INTERACTION",
        "RAG_EVALUATION", "AGENT_TRAJECTORY", "MULTI_AGENT",
        "REALTIME_MULTIMODAL", "EXTERNAL_REPRODUCTION", "HARDWARE_DEPENDENT",
    ]
    assert [item.value for item in RegistryStatus] == [
        "DISCOVERED", "CANDIDATE", "REVIEW_REQUIRED", "REGISTERED",
        "REJECTED", "SUPERSEDED", "ARCHIVED",
    ]
    assert [item.value for item in PreparationStatus] == [
        "NOT_PREPARED", "DEPENDENCY_BLOCKED", "LICENSE_BLOCKED",
        "CREDENTIAL_BLOCKED", "HARDWARE_BLOCKED", "READY", "PREPARATION_FAILED",
    ]
    assert [item.value for item in RunStatus] == [
        "PENDING_APPROVAL", "APPROVED", "QUEUED", "PREPARING", "RUNNING",
        "CANCELLING", "CANCELLED", "TIMED_OUT", "COMPLETED", "FAILED",
        "INTERRUPTED",
    ]
    assert [item.value for item in ResultStatus] == [
        "PASSED", "FAILED", "PARTIAL", "INCONCLUSIVE", "NOT_REPRODUCIBLE",
        "ENVIRONMENT_BLOCKED", "DEPENDENCY_BLOCKED", "SKIPPED", "INVALID",
    ]
    assert [item.value for item in GateType] == [
        "THRESHOLD", "RANGE", "BOOLEAN", "EXACT_MATCH", "SET_MEMBERSHIP",
        "CUSTOM_DETERMINISTIC", "MANUAL_REVIEW",
    ]
    assert [item.value for item in ArtifactType] == [
        "STDOUT", "STDERR", "LOG", "METRICS", "TRAJECTORY", "DATASET",
        "MODEL_OUTPUT", "SCREENSHOT", "REPORT", "CHECKPOINT", "DIFF",
        "ENVIRONMENT", "CUSTOM",
    ]
    assert [item.value for item in RiskLevel] == ["LOW", "MEDIUM", "HIGH", "CRITICAL"]


def test_experiment_id_pattern_contract() -> None:
    pattern = re.compile(r"^EXP-([a-z0-9]+-)*[a-z0-9]+$")
    assert pattern.match("EXP-aab-4-1")
    assert not pattern.match("EXP-4-1-")


def test_result_status_schema_extended(repo_root: Path) -> None:
    schema = yaml.safe_load(
        (repo_root / "schemas" / "experiment-result.schema.yaml").read_text(encoding="utf-8")
    )
    Draft202012Validator.check_schema(schema)
    status_enum = schema["properties"]["status"]["enum"]
    for value in (
        "PASSED", "FAILED", "PARTIAL", "NOT_REPRODUCIBLE", "SKIPPED",
        "INCONCLUSIVE", "ENVIRONMENT_BLOCKED", "DEPENDENCY_BLOCKED", "INVALID",
    ):
        assert value in status_enum
    valid = yaml.safe_load(
        (repo_root / "schemas" / "examples" / "valid" / "experiment-result.yaml").read_text(
            encoding="utf-8"
        )
    )
    assert valid["status"] == "INCONCLUSIVE"


def test_evidence_vocabulary_includes_adr_0004() -> None:
    nodes = {node.value for node in EvidenceNodeType}
    edges = {edge.value for edge in EvidenceEdgeType}
    for node in ("ExperimentVersion", "ExperimentResult", "Environment", "ExperimentGate"):
        assert node in nodes
    for edge in (
        "DECLARED_BY", "REGISTERED_FROM", "VERSION_OF", "EXECUTED_AS",
        "PRODUCED", "MEASURED_BY", "EVALUATED_BY", "PASSED_GATE",
        "FAILED_GATE", "RUN_IN",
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

    # aes-experiments local matrix is a subset of the registry (experiment domain).
    for (from_type, edge_type), targets in EXPERIMENT_EDGE_COMBOS.items():
        for to_type in targets:
            assert (from_type, edge_type, to_type) in registry_combos, (
                f"missing registry combo {from_type} -{edge_type}-> {to_type}"
            )

    # aes-knowledge ALLOWED_COMBOS contains every registry combo.
    for from_type, edge_type, to_type in registry_combos:
        allowed = ALLOWED_COMBOS.get(
            (EvidenceNodeType(from_type), EvidenceEdgeType(edge_type))
        )
        assert allowed is not None, f"knowledge graph missing combo {from_type}-{edge_type}->{to_type}"
        assert EvidenceNodeType(to_type) in allowed


def test_manifest_hash_is_deterministic() -> None:
    from aes_experiments.model import ExperimentManifest

    manifest = ExperimentManifest(
        experiment_id="EXP-aab-4-1",
        version=1,
        title="记忆实验",
        description="purpose",
        chapter="第 4 章",
        source_snapshot_id="snap-1",
        source_path="book/chapter4.md",
    )
    assert manifest.hash_payload() == manifest.hash_payload()


def test_registry_schema_count_unchanged(repo_root: Path) -> None:
    schemas = sorted((repo_root / "schemas").glob("*.schema.yaml"))
    assert len(schemas) == 21
