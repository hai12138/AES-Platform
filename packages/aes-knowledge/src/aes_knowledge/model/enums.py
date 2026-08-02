"""Machine-stable enums for the knowledge domain (S4)."""

from __future__ import annotations

from enum import Enum


class KnowledgeType(str, Enum):
    # Frozen camelCase values (knowledge-atom.schema.yaml, S0).
    CONCEPT = "Concept"
    PRINCIPLE = "Principle"
    PATTERN = "Pattern"
    ANTI_PATTERN = "AntiPattern"
    DECISION_GUIDE = "DecisionGuide"
    PROCEDURE = "Procedure"
    CHECKLIST = "Checklist"
    METRIC = "Metric"
    CONSTRAINT = "Constraint"
    FAILURE_MODE = "FailureMode"
    EXPERIMENT_CLAIM = "ExperimentClaim"
    EVIDENCE_CLAIM = "EvidenceClaim"
    OPEN_QUESTION = "OpenQuestion"


class GenerationMethod(str, Enum):
    DETERMINISTIC = "DETERMINISTIC"
    MODEL_ASSISTED = "MODEL_ASSISTED"
    MANUAL = "MANUAL"


class ReviewStatus(str, Enum):
    GENERATED = "GENERATED"
    REVIEW_REQUIRED = "REVIEW_REQUIRED"
    ACCEPTED = "ACCEPTED"
    REJECTED = "REJECTED"
    SUPERSEDED = "SUPERSEDED"
    ARCHIVED = "ARCHIVED"  # ADR-0003 extension


class RunStatus(str, Enum):
    PENDING = "PENDING"
    RUNNING = "RUNNING"
    COMPLETED = "COMPLETED"
    PARTIAL = "PARTIAL"
    FAILED = "FAILED"


class EvidenceNodeType(str, Enum):
    # Frozen node vocabulary (EVIDENCE-MODEL.md) + ADR-0003 extensions.
    SOURCE_SNAPSHOT = "SourceSnapshot"
    SOURCE_FILE = "SourceFile"
    SOURCE_BLOCK = "SourceBlock"
    KNOWLEDGE_ATOM = "KnowledgeAtom"
    EXPERIMENT = "Experiment"
    EXPERIMENT_RUN = "ExperimentRun"
    EVIDENCE_ARTIFACT = "EvidenceArtifact"
    RULE_CANDIDATE = "RuleCandidate"
    STANDARD_RULE = "StandardRule"
    PROFILE = "Profile"
    VALIDATOR_CHECK = "ValidatorCheck"
    WORKFLOW = "Workflow"
    SKILL = "Skill"
    PROJECT_FINDING = "ProjectFinding"
    MIGRATION_ACTION = "MigrationAction"
    COMPILE_RUN = "CompileRun"
    ATOMIZATION_RUN = "AtomizationRun"
    REVIEW_DECISION = "ReviewDecision"
    EXPERIMENT_DECLARATION = "ExperimentDeclaration"
    EXTERNAL_REFERENCE = "ExternalReference"


class EvidenceEdgeType(str, Enum):
    # Frozen edge vocabulary (EVIDENCE-MODEL.md) + ADR-0003 extensions.
    CONTAINS = "CONTAINS"
    DERIVED_FROM = "DERIVED_FROM"
    SUPPORTS = "SUPPORTS"
    CONTRADICTS = "CONTRADICTS"
    VERIFIES = "VERIFIES"
    PARTIALLY_VERIFIES = "PARTIALLY_VERIFIES"
    INVALIDATES = "INVALIDATES"
    IMPLEMENTS = "IMPLEMENTS"
    USED_BY = "USED_BY"
    APPLIES_TO = "APPLIES_TO"
    VIOLATES = "VIOLATES"
    REMEDIATED_BY = "REMEDIATED_BY"
    SUPERSEDES = "SUPERSEDES"
    COMPILED_FROM = "COMPILED_FROM"
    REFINES = "REFINES"
    DUPLICATES = "DUPLICATES"
    RELATED_TO = "RELATED_TO"
    DECLARES_EXPERIMENT = "DECLARES_EXPERIMENT"
    REFERENCES_EXTERNAL = "REFERENCES_EXTERNAL"
    REVIEWED_AS = "REVIEWED_AS"


class ReviewDecisionType(str, Enum):
    ACCEPT = "ACCEPT"
    REJECT = "REJECT"
    SUPERSEDE = "SUPERSEDE"
    ARCHIVE = "ARCHIVE"


class ReviewerType(str, Enum):
    HUMAN = "HUMAN"
    AUTO_RULE = "AUTO_RULE"


class DedupKind(str, Enum):
    EXACT = "EXACT"
    NORMALIZED = "NORMALIZED"
    NEAR = "NEAR"
    SUPPLEMENTARY = "SUPPLEMENTARY"
    CONFLICT = "CONFLICT"
    VERSION = "VERSION"
    DIFFERENT_SCOPE = "DIFFERENT_SCOPE"


class SourceRole(str, Enum):
    PRIMARY = "PRIMARY"
    SUPPORTING = "SUPPORTING"
