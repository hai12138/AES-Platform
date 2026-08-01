"""Evidence graph, processing chain and schema traceability field checks."""

from __future__ import annotations

from pathlib import Path

import yaml

NODES = [
    "SourceSnapshot", "SourceFile", "SourceBlock", "KnowledgeAtom", "Experiment",
    "ExperimentRun", "EvidenceArtifact", "RuleCandidate", "StandardRule", "Profile",
    "ValidatorCheck", "Workflow", "Skill", "ProjectFinding", "MigrationAction",
]

EDGES = [
    "CONTAINS", "DERIVED_FROM", "SUPPORTS", "CONTRADICTS", "VERIFIES",
    "PARTIALLY_VERIFIES", "INVALIDATES", "IMPLEMENTS", "USED_BY", "APPLIES_TO",
    "VIOLATES", "REMEDIATED_BY", "SUPERSEDES",
]

TRACE_CHAIN = "项目文件 → 校验器 → AES 规则 → 知识原子 → 书籍原文 → 实验 → 实验结果"
BOOK_CHAIN = ["Book", "Knowledge", "Evidence", "Standard", "Workflow", "Skill", "Validator", "Project Improvement"]

SCHEMA_FIELDS: dict[str, tuple[list[str], dict[str, list[str]]]] = {
    "source-snapshot": (["commit_sha", "content_hash"], {}),
    "source-block": (["snapshot_id", "source_location"], {}),
    "knowledge-atom": (["source_blocks", "content_hash"], {}),
    "rule-candidate": (["source_knowledge", "evidence_level"], {}),
    "standard-rule": (["provenance", "evidence_level"], {}),
    "experiment-manifest": (["source_snapshot", "source_path", "acceptance_gates"], {}),
    "experiment-result": (["experiment_id", "evidence_artifacts"], {}),
    "validation-result": (["findings"], {"findings": ["rule_id", "file_path"]}),
    "evaluation-result": (["dataset_id"], {}),
    "migration-plan": (["baseline_report_ref"], {}),
    "project-lock": (["standards_version"], {}),
    "skill-manifest": (["workflows", "license"], {}),
}


def test_evidence_model_defines_all_nodes_and_edges(repo_root: Path) -> None:
    text = (repo_root / "docs/architecture/EVIDENCE-MODEL.md").read_text(encoding="utf-8")
    for node in NODES:
        assert node in text, f"missing evidence node {node}"
    for edge in EDGES:
        assert edge in text, f"missing evidence edge {edge}"


def test_evidence_model_defines_full_trace_chain(repo_root: Path) -> None:
    text = (repo_root / "docs/architecture/EVIDENCE-MODEL.md").read_text(encoding="utf-8")
    assert TRACE_CHAIN in text


def test_book_kernel_defines_ordered_chain(repo_root: Path) -> None:
    text = (repo_root / "docs/architecture/BOOK-KERNEL-DESIGN.md").read_text(encoding="utf-8")
    pos = 0
    for token in BOOK_CHAIN:
        found = text.find(token, pos)
        assert found >= 0, f"chain token {token!r} missing or out of order"
        pos = found + len(token)


def test_schemas_carry_traceability_fields(repo_root: Path) -> None:
    for base, (top_fields, nested) in SCHEMA_FIELDS.items():
        schema = yaml.safe_load((repo_root / "schemas" / f"{base}.schema.yaml").read_text(encoding="utf-8"))
        required = set(schema.get("required", []))
        for field in top_fields:
            assert field in required, f"{base}.schema.yaml missing required field {field}"
        properties = schema.get("properties", {})
        for field, item_required in nested.items():
            item = properties[field]["items"]
            for subfield in item_required:
                assert subfield in item.get("required", []), (
                    f"{base}.schema.yaml missing nested field {field}.{subfield}"
                )
