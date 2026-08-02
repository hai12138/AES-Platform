"""Typed domain objects for the standards and governance domain (S6)."""

from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass, field
from datetime import datetime
from typing import Any

from aes_standards.model.enums import (
    CandidateReviewStatus,
    ChangeKind,
    ConflictType,
    EvidenceLevel,
    ExceptionStatus,
    GenerationMethod,
    ReleaseStatus,
    RuleLevel,
    RuleStatus,
    VerificationType,
)


def sha256_hex(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def canonical_json(data: dict[str, Any]) -> str:
    return json.dumps(data, ensure_ascii=False, sort_keys=True, separators=(",", ":"), default=str)


def _iso(value: datetime | None) -> str | None:
    return value.isoformat() if value is not None else None


def _dt(value: str | datetime | None) -> datetime | None:
    if value is None or isinstance(value, datetime):
        return value
    return datetime.fromisoformat(str(value).replace("Z", "+00:00"))


@dataclass(frozen=True)
class VerificationSpec:
    verification_type: VerificationType
    validator_capability: str = ""
    inputs: list[str] = field(default_factory=list)
    expected_evidence: str = ""
    pass_condition: str = ""
    fail_condition: str = ""
    review_condition: str = ""
    false_positive_risks: list[str] = field(default_factory=list)
    false_negative_risks: list[str] = field(default_factory=list)
    applicable_languages: list[str] = field(default_factory=list)
    applicable_frameworks: list[str] = field(default_factory=list)
    parameters: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["verification_type"] = self.verification_type.value
        return data

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "VerificationSpec":
        return cls(
            verification_type=VerificationType(data.get("verification_type", "MANUAL")),
            validator_capability=str(data.get("validator_capability", "")),
            inputs=list(data.get("inputs") or []),
            expected_evidence=str(data.get("expected_evidence", "")),
            pass_condition=str(data.get("pass_condition", "")),
            fail_condition=str(data.get("fail_condition", "")),
            review_condition=str(data.get("review_condition", "")),
            false_positive_risks=list(data.get("false_positive_risks") or []),
            false_negative_risks=list(data.get("false_negative_risks") or []),
            applicable_languages=list(data.get("applicable_languages") or []),
            applicable_frameworks=list(data.get("applicable_frameworks") or []),
            parameters=dict(data.get("parameters") or {}),
        )


@dataclass(frozen=True)
class EvidenceAssessment:
    evidence_level: EvidenceLevel
    atom_sources: list[str] = field(default_factory=list)
    experiment_sources: list[str] = field(default_factory=list)
    project_validation_count: int = 0
    detail: dict[str, Any] = field(default_factory=dict)
    review_status: str = "GENERATED"
    calculated_at: datetime | None = None

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["evidence_level"] = self.evidence_level.value
        data["calculated_at"] = _iso(self.calculated_at)
        return data


@dataclass(frozen=True)
class RuleParameter:
    name: str
    type: str = "integer"
    default: Any = None
    minimum: float | None = None
    maximum: float | None = None
    unit: str | None = None
    source: str = "rule"
    description: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "RuleParameter":
        return cls(
            name=str(data.get("name", "")),
            type=str(data.get("type", "integer")),
            default=data.get("default"),
            minimum=data.get("minimum"),
            maximum=data.get("maximum"),
            unit=data.get("unit"),
            source=str(data.get("source", "rule")),
            description=str(data.get("description", "")),
        )


@dataclass(frozen=True)
class RuleCandidate:
    candidate_id: str
    version: int
    title: str
    summary: str
    description: str
    proposed_level: RuleLevel
    proposed_status: RuleStatus
    category: str
    domain: str
    rationale: str
    applies_to: str
    requirements: list[str]
    prohibited_behaviors: list[str]
    risk_if_violated: str
    remediation: str
    verification_spec: VerificationSpec
    source_knowledge: list[str]
    source_experiments: list[str]
    source_rules: list[str]
    evidence_level: EvidenceLevel
    evidence_assessment: EvidenceAssessment
    generation_method: GenerationMethod
    compiler_id: str
    compiler_version: str
    model_provider: str | None = None
    model_name: str | None = None
    prompt_version: str | None = None
    confidence: float = 0.0
    review_status: CandidateReviewStatus = CandidateReviewStatus.GENERATED
    review_reason: str | None = None
    parameters: dict[str, Any] = field(default_factory=dict)
    dependencies: list[str] = field(default_factory=list)
    conflicts: list[str] = field(default_factory=list)
    content_hash: str = ""
    created_at: datetime | None = None
    updated_at: datetime | None = None

    def hash_payload(self) -> str:
        data = self.to_dict()
        for key in ("content_hash", "created_at", "updated_at"):
            data.pop(key, None)
        return sha256_hex(canonical_json(data))

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["proposed_level"] = self.proposed_level.value
        data["proposed_status"] = self.proposed_status.value
        data["evidence_level"] = self.evidence_level.value
        data["generation_method"] = self.generation_method.value
        data["review_status"] = self.review_status.value
        data["verification_spec"] = self.verification_spec.to_dict()
        data["evidence_assessment"] = self.evidence_assessment.to_dict()
        data["created_at"] = _iso(self.created_at)
        data["updated_at"] = _iso(self.updated_at)
        return data

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "RuleCandidate":
        return cls(
            candidate_id=str(data["candidate_id"]),
            version=int(data.get("version", 1)),
            title=str(data.get("title", "")),
            summary=str(data.get("summary", "")),
            description=str(data.get("description", "")),
            proposed_level=RuleLevel(data.get("proposed_level", "MAY")),
            proposed_status=RuleStatus(data.get("proposed_status", "DRAFT")),
            category=str(data.get("category", "")),
            domain=str(data.get("domain", "AES-100")),
            rationale=str(data.get("rationale", "")),
            applies_to=str(data.get("applies_to", "")),
            requirements=list(data.get("requirements") or []),
            prohibited_behaviors=list(data.get("prohibited_behaviors") or []),
            risk_if_violated=str(data.get("risk_if_violated", "")),
            remediation=str(data.get("remediation", "")),
            verification_spec=VerificationSpec.from_dict(
                data.get("verification_spec") or {"verification_type": "MANUAL"}
            ),
            source_knowledge=list(data.get("source_knowledge") or []),
            source_experiments=list(data.get("source_experiments") or []),
            source_rules=list(data.get("source_rules") or []),
            evidence_level=EvidenceLevel(data.get("evidence_level", "E0")),
            evidence_assessment=EvidenceAssessment(
                evidence_level=EvidenceLevel(data.get("evidence_level", "E0")),
                detail=dict(data.get("evidence_assessment") or {}),
            ),
            generation_method=GenerationMethod(
                data.get("generation_method", "DETERMINISTIC")
            ),
            compiler_id=str(data.get("compiler_id", "")),
            compiler_version=str(data.get("compiler_version", "")),
            model_provider=data.get("model_provider"),
            model_name=data.get("model_name"),
            prompt_version=data.get("prompt_version"),
            confidence=float(data.get("confidence", 0.0)),
            review_status=CandidateReviewStatus(data.get("review_status", "GENERATED")),
            review_reason=data.get("review_reason"),
            parameters=dict(data.get("parameters") or {}),
            dependencies=list(data.get("dependencies") or []),
            conflicts=list(data.get("conflicts") or []),
            content_hash=str(data.get("content_hash", "")),
            created_at=_dt(data.get("created_at")),
            updated_at=_dt(data.get("updated_at")),
        )


@dataclass(frozen=True)
class StandardRule:
    rule_id: str
    rule_version: str
    title: str
    description: str
    level: RuleLevel
    status: RuleStatus
    category: str
    domain: str
    scope: str
    applies_to: str
    requirement: str
    rationale: str
    risk: str
    remediation: str
    verification: VerificationSpec
    evidence_level: EvidenceLevel
    provenance: dict[str, Any]
    parameters: dict[str, Any]
    dependencies: list[dict[str, str]]
    conflicts: list[str]
    exceptions: list[str] = field(default_factory=list)
    evidence_refs: list[str] = field(default_factory=list)
    candidate_refs: list[str] = field(default_factory=list)
    supersedes: list[str] = field(default_factory=list)
    superseded_by: str | None = None
    introduced_in: str | None = None
    deprecated_in: str | None = None
    removed_in: str | None = None
    maintainer: str = "aes"
    reviewed_at: datetime | None = None
    content_hash: str = ""

    def hash_payload(self) -> str:
        data = self.to_dict()
        data.pop("content_hash", None)
        return sha256_hex(canonical_json(data))

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["level"] = self.level.value
        data["status"] = self.status.value
        data["evidence_level"] = self.evidence_level.value
        data["verification"] = self.verification.to_dict()
        data["reviewed_at"] = _iso(self.reviewed_at)
        return data

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "StandardRule":
        return cls(
            rule_id=str(data["rule_id"]),
            rule_version=str(data.get("rule_version", "1.0.0")),
            title=str(data.get("title", "")),
            description=str(data.get("description", "")),
            level=RuleLevel(data.get("level", "SHOULD")),
            status=RuleStatus(data.get("status", "DRAFT")),
            category=str(data.get("category", "")),
            domain=str(data.get("domain", "AES-100")),
            scope=str(data.get("scope", "")),
            applies_to=str(data.get("applies_to", "")),
            requirement=str(data.get("requirement", "")),
            rationale=str(data.get("rationale", "")),
            risk=str(data.get("risk", "")),
            remediation=str(data.get("remediation", "")),
            verification=VerificationSpec.from_dict(
                data.get("verification") or {"verification_type": "MANUAL"}
            ),
            evidence_level=EvidenceLevel(data.get("evidence_level", "E0")),
            provenance=dict(data.get("provenance") or {}),
            parameters=dict(data.get("parameters") or {}),
            dependencies=list(data.get("dependencies") or []),
            conflicts=list(data.get("conflicts") or []),
            exceptions=list(data.get("exceptions") or []),
            evidence_refs=list(data.get("evidence_refs") or []),
            candidate_refs=list(data.get("candidate_refs") or []),
            supersedes=list(data.get("supersedes") or []),
            superseded_by=data.get("superseded_by"),
            introduced_in=data.get("introduced_in"),
            deprecated_in=data.get("deprecated_in"),
            removed_in=data.get("removed_in"),
            maintainer=str(data.get("maintainer", "aes")),
            reviewed_at=_dt(data.get("reviewed_at")),
            content_hash=str(data.get("content_hash", "")),
        )


@dataclass(frozen=True)
class Profile:
    profile_id: str
    version: str
    name: str
    title: str
    description: str
    status: RuleStatus
    base_profiles: list[str]
    enabled_rule_scopes: list[str]
    rules: list[str]
    excludes: list[str]
    rule_parameters: dict[str, Any]
    protected_rule_scope: list[str]
    required_capabilities: list[str]
    recommended_skills: list[str]
    required_evaluations: list[str]
    conflict_resolutions: list[dict[str, Any]]
    templates: list[str]
    content_hash: str
    introduced_in: str | None = None

    def hash_payload(self) -> str:
        data = self.to_dict()
        data.pop("content_hash", None)
        return sha256_hex(canonical_json(data))

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["status"] = self.status.value
        return data

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Profile":
        return cls(
            profile_id=str(data["profile_id"]),
            version=str(data.get("version", "1.0.0")),
            name=str(data.get("name", data["profile_id"])),
            title=str(data.get("title", "")),
            description=str(data.get("description", "")),
            status=RuleStatus(data.get("status", "DRAFT")),
            base_profiles=list(data.get("base_profiles") or []),
            enabled_rule_scopes=list(data.get("enabled_rule_scopes") or []),
            rules=list(data.get("rules") or []),
            excludes=list(data.get("excludes") or []),
            rule_parameters=dict(data.get("rule_parameters") or {}),
            protected_rule_scope=list(data.get("protected_rule_scope") or []),
            required_capabilities=list(data.get("required_capabilities") or []),
            recommended_skills=list(data.get("recommended_skills") or []),
            required_evaluations=list(data.get("required_evaluations") or []),
            conflict_resolutions=list(data.get("conflict_resolutions") or []),
            templates=list(data.get("templates") or []),
            content_hash=str(data.get("content_hash", "")),
            introduced_in=data.get("introduced_in"),
        )


@dataclass(frozen=True)
class ProfileResolved:
    profile_ids: list[str]
    rules: list[str]
    rule_parameters: dict[str, Any]
    diagnostics: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class StandardRelease:
    release_id: str
    version: str
    title: str
    description: str
    status: ReleaseStatus
    rule_ids: list[str]
    profile_ids: list[str]
    snapshot_id: str
    content_hash: str
    created_at: datetime | None = None

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["status"] = self.status.value
        data["created_at"] = _iso(self.created_at)
        return data


@dataclass(frozen=True)
class StandardSnapshot:
    snapshot_id: str
    release_version: str
    rules: list[dict[str, Any]]
    profiles: list[dict[str, Any]]
    content_hash: str
    created_at: datetime | None = None

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["created_at"] = _iso(self.created_at)
        return data


@dataclass(frozen=True)
class ExceptionRecord:
    exception_id: str
    rule_id: str
    rule_version: str
    scope: str
    reason: str
    risk_acceptance: str
    approved_by: str
    status: ExceptionStatus
    created_at: datetime
    expires_at: datetime | None
    review_at: datetime | None
    project_id: str | None = None
    profile_id: str | None = None
    evidence: str = ""
    compensating_controls: list[str] = field(default_factory=list)

    def is_active(self, now: datetime | None = None) -> bool:
        if self.status is not ExceptionStatus.APPROVED:
            return False
        if self.expires_at is None:
            return False
        current = now or datetime.now().astimezone().replace(tzinfo=None)
        return current <= self.expires_at

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["status"] = self.status.value
        data["created_at"] = _iso(self.created_at)
        data["expires_at"] = _iso(self.expires_at)
        data["review_at"] = _iso(self.review_at)
        return data


@dataclass(frozen=True)
class GovernanceReview:
    review_id: str
    target_type: str
    target_id: str
    decision: str
    reviewer_id: str
    reason: str
    evidence_level_before: str | None = None
    evidence_level_after: str | None = None
    created_at: datetime | None = None

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["created_at"] = _iso(self.created_at)
        return data


@dataclass(frozen=True)
class MigrationChange:
    rule_id: str
    change_kind: ChangeKind
    from_version: str | None
    to_version: str | None
    note: str = ""

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["change_kind"] = self.change_kind.value
        return data


@dataclass(frozen=True)
class MigrationManifest:
    migration_id: str
    from_standard: str
    to_standard: str
    rule_changes: list[MigrationChange]
    profile_changes: list[MigrationChange]
    parameter_changes: list[dict[str, Any]]
    deprecated_rules: list[str]
    replacement_rules: list[str]
    breaking_changes: list[str]
    project_actions: list[str]
    validator_requirements: list[str]
    rollback: str

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["rule_changes"] = [change.to_dict() for change in self.rule_changes]
        data["profile_changes"] = [change.to_dict() for change in self.profile_changes]
        return data


@dataclass(frozen=True)
class CompilerRun:
    run_id: str
    compiler_version: str
    prompt_version: str
    status: str
    input_hash: str
    output_hash: str | None
    counts: dict[str, int]
    diagnostics: list[dict[str, Any]]
    incremental: bool
    based_on_run_id: str | None
    started_at: datetime
    completed_at: datetime | None

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["started_at"] = _iso(self.started_at)
        data["completed_at"] = _iso(self.completed_at)
        return data
