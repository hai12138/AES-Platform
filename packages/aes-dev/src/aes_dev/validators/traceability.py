"""Evidence-graph and traceability-model validation."""

from __future__ import annotations

from pathlib import Path

from aes_dev.validators.schemas import load_schema

EVIDENCE_NODES = [
    "SourceSnapshot", "SourceFile", "SourceBlock", "KnowledgeAtom", "Experiment",
    "ExperimentRun", "EvidenceArtifact", "RuleCandidate", "StandardRule", "Profile",
    "ValidatorCheck", "Workflow", "Skill", "ProjectFinding", "MigrationAction",
    # ADR-0003 (S4)
    "CompileRun", "AtomizationRun", "ReviewDecision", "ExperimentDeclaration",
    "ExternalReference",
    # ADR-0004 (S5)
    "ExperimentVersion", "ExperimentResult", "Environment", "ExperimentGate",
    # ADR-0005 (S6)
    "StandardRuleVersion", "StandardRelease", "StandardSnapshot", "Exception",
    "GovernanceReview",
]

EVIDENCE_EDGES = [
    "CONTAINS", "DERIVED_FROM", "SUPPORTS", "CONTRADICTS", "VERIFIES",
    "PARTIALLY_VERIFIES", "INVALIDATES", "IMPLEMENTS", "USED_BY", "APPLIES_TO",
    "VIOLATES", "REMEDIATED_BY", "SUPERSEDES",
    # ADR-0003 (S4)
    "COMPILED_FROM", "REFINES", "DUPLICATES", "RELATED_TO",
    "DECLARES_EXPERIMENT", "REFERENCES_EXTERNAL", "REVIEWED_AS",
    # ADR-0004 (S5)
    "DECLARED_BY", "REGISTERED_FROM", "VERSION_OF", "EXECUTED_AS",
    "PRODUCED", "MEASURED_BY", "EVALUATED_BY", "PASSED_GATE", "FAILED_GATE",
    "RUN_IN",
    # ADR-0005 (S6)
    "PROPOSES", "PROMOTED_TO", "INCLUDED_IN", "REQUIRES", "CONFLICTS_WITH",
    "EXEMPTED_BY", "RELEASED_IN",
]

CHAIN_TOKENS = [
    "Book", "Knowledge", "Evidence", "Standard", "Workflow", "Skill", "Validator",
    "Project Improvement",
]

TRACE_CHAIN_SENTENCE = "项目文件 → 校验器 → AES 规则 → 知识原子 → 书籍原文 → 实验 → 实验结果"

# schema file -> (top-level required field, nested path for item-level required fields)
SCHEMA_TRACE_FIELDS: dict[str, tuple[list[str], dict[str, list[str]]]] = {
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


def _subsequence_present(text: str, tokens: list[str]) -> bool:
    pos = 0
    for token in tokens:
        found = text.find(token, pos)
        if found < 0:
            return False
        pos = found + len(token)
    return True


def validate_traceability_model(root: Path) -> list[str]:
    """Return a list of traceability validation errors (empty when the model is complete)."""
    errors: list[str] = []

    evidence_doc = root / "docs/architecture/EVIDENCE-MODEL.md"
    if evidence_doc.exists():
        evidence_text = evidence_doc.read_text(encoding="utf-8")
        for node in EVIDENCE_NODES:
            if node not in evidence_text:
                errors.append(f"EVIDENCE-MODEL.md: missing node {node}")
        for edge in EVIDENCE_EDGES:
            if edge not in evidence_text:
                errors.append(f"EVIDENCE-MODEL.md: missing edge {edge}")
        if TRACE_CHAIN_SENTENCE not in evidence_text:
            errors.append("EVIDENCE-MODEL.md: missing full trace chain sentence")
    else:
        errors.append("EVIDENCE-MODEL.md is missing")

    book_doc = root / "docs/architecture/BOOK-KERNEL-DESIGN.md"
    if book_doc.exists():
        book_text = book_doc.read_text(encoding="utf-8")
        if not _subsequence_present(book_text, CHAIN_TOKENS):
            errors.append("BOOK-KERNEL-DESIGN.md: processing chain is incomplete or out of order")
    else:
        errors.append("BOOK-KERNEL-DESIGN.md is missing")

    for base, (top_fields, nested) in SCHEMA_TRACE_FIELDS.items():
        schema_path = root / "schemas" / f"{base}.schema.yaml"
        if not schema_path.exists():
            errors.append(f"schema {base}.schema.yaml is missing")
            continue
        try:
            schema = load_schema(schema_path)
        except Exception as exc:  # noqa: BLE001 - report load failures uniformly
            errors.append(f"schema {base}.schema.yaml: {exc}")
            continue
        required = set(schema.get("required", []))
        for field in top_fields:
            if field not in required:
                errors.append(f"schema {base}.schema.yaml: required field '{field}' is missing")
        properties = schema.get("properties", {})
        for field, item_required in nested.items():
            item = properties.get(field, {}).get("items", {})
            for subfield in item_required:
                if subfield not in set(item.get("required", [])):
                    errors.append(
                        f"schema {base}.schema.yaml: nested field '{field}.{subfield}' is missing"
                    )
    return errors
