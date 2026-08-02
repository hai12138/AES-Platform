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
    # Frozen node vocabulary (EVIDENCE-MODEL.md) + ADR-0003/0004/0005 extensions.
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
    EXPERIMENT_VERSION = "ExperimentVersion"      # ADR-0004
    EXPERIMENT_RESULT = "ExperimentResult"        # ADR-0004
    ENVIRONMENT = "Environment"                   # ADR-0004
    EXPERIMENT_GATE = "ExperimentGate"            # ADR-0004
    STANDARD_RULE_VERSION = "StandardRuleVersion" # ADR-0005
    STANDARD_RELEASE = "StandardRelease"          # ADR-0005
    STANDARD_SNAPSHOT = "StandardSnapshot"        # ADR-0005
    EXCEPTION = "Exception"                       # ADR-0005
    GOVERNANCE_REVIEW = "GovernanceReview"        # ADR-0005


class EvidenceEdgeType(str, Enum):
    # Frozen edge vocabulary (EVIDENCE-MODEL.md) + ADR-0003/0004/0005 extensions.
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
    DECLARED_BY = "DECLARED_BY"                   # ADR-0004
    REGISTERED_FROM = "REGISTERED_FROM"           # ADR-0004
    VERSION_OF = "VERSION_OF"                     # ADR-0004
    EXECUTED_AS = "EXECUTED_AS"                   # ADR-0004
    PRODUCED = "PRODUCED"                         # ADR-0004
    MEASURED_BY = "MEASURED_BY"                   # ADR-0004
    EVALUATED_BY = "EVALUATED_BY"                 # ADR-0004
    PASSED_GATE = "PASSED_GATE"                   # ADR-0004
    FAILED_GATE = "FAILED_GATE"                   # ADR-0004
    RUN_IN = "RUN_IN"                             # ADR-0004
    PROPOSES = "PROPOSES"                         # ADR-0005
    PROMOTED_TO = "PROMOTED_TO"                   # ADR-0005
    INCLUDED_IN = "INCLUDED_IN"                   # ADR-0005
    REQUIRES = "REQUIRES"                         # ADR-0005
    CONFLICTS_WITH = "CONFLICTS_WITH"             # ADR-0005
    EXEMPTED_BY = "EXEMPTED_BY"                   # ADR-0005
    RELEASED_IN = "RELEASED_IN"                   # ADR-0005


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
