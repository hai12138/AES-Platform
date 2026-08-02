"""Data models for the S8 validator."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from aes_validator.model.enums import (
    ApplicabilityStatus,
    EvidenceType,
    FindingStatus,
    Severity,
)


@dataclass(frozen=True)
class Evidence:
    evidence_id: str
    evidence_type: EvidenceType
    file: str
    location: dict[str, Any] | None
    excerpt: str
    normalized_value: str
    collector: str
    collector_version: str
    content_hash: str
    redaction: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "evidence_id": self.evidence_id,
            "evidence_type": self.evidence_type.value,
            "file": self.file,
            "location": self.location,
            "excerpt": self.excerpt,
            "normalized_value": self.normalized_value,
            "collector": self.collector,
            "collector_version": self.collector_version,
            "content_hash": self.content_hash,
            "redaction": self.redaction,
        }


@dataclass(frozen=True)
class Finding:
    finding_id: str
    audit_id: str
    rule_id: str
    rule_version: str
    profile_ids: list[str]
    validator_id: str
    validator_version: str
    status: FindingStatus
    severity: Severity
    confidence: float
    title: str
    message: str
    file: str
    start_line: int | None
    end_line: int | None
    start_column: int | None
    end_column: int | None
    evidence: list[Evidence]
    evidence_hash: str
    risk: str
    remediation: str
    exception: str
    related_findings: list[str]
    detected_at: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "finding_id": self.finding_id,
            "audit_id": self.audit_id,
            "rule_id": self.rule_id,
            "rule_version": self.rule_version,
            "profile_ids": self.profile_ids,
            "validator_id": self.validator_id,
            "validator_version": self.validator_version,
            "status": self.status.value,
            "severity": self.severity.value,
            "confidence": round(self.confidence, 3),
            "title": self.title,
            "message": self.message,
            "file": self.file,
            "start_line": self.start_line,
            "end_line": self.end_line,
            "start_column": self.start_column,
            "end_column": self.end_column,
            "evidence": [evidence.to_dict() for evidence in self.evidence],
            "evidence_hash": self.evidence_hash,
            "risk": self.risk,
            "remediation": self.remediation,
            "exception": self.exception,
            "related_findings": self.related_findings,
            "detected_at": self.detected_at,
        }


@dataclass(frozen=True)
class RuleApplicability:
    rule_id: str
    rule_version: str
    status: ApplicabilityStatus
    reason: str
    profile_ids: list[str] = field(default_factory=list)
    evidence: str = ""


@dataclass(frozen=True)
class ValidatorRun:
    validator_id: str
    validator_version: str
    status: str
    started_at: datetime | None
    completed_at: datetime | None
    duration_ms: float
    diagnostics: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class AuditScore:
    must_total: int
    must_passed: int
    must_failed: int
    must_exempted: int
    should_total: int
    should_passed: int
    should_failed: int
    should_exempted: int
    review_required: int
    not_checked: int
    not_applicable: int
    validator_errors: int
    coverage: float
    overall_score: float
    overall_status: str
    scoring_version: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "must_total": self.must_total,
            "must_passed": self.must_passed,
            "must_failed": self.must_failed,
            "must_exempted": self.must_exempted,
            "should_total": self.should_total,
            "should_passed": self.should_passed,
            "should_failed": self.should_failed,
            "should_exempted": self.should_exempted,
            "review_required": self.review_required,
            "not_checked": self.not_checked,
            "not_applicable": self.not_applicable,
            "validator_errors": self.validator_errors,
            "coverage": round(self.coverage, 4),
            "overall_score": round(self.overall_score, 4),
            "overall_status": self.overall_status,
            "scoring_version": self.scoring_version,
        }


@dataclass(frozen=True)
class Audit:
    audit_id: str
    project_id: str
    scan_id: str
    standard_release: str
    standard_snapshot: str
    standard_fingerprint: str
    profile_ids: list[str]
    profile_versions: dict[str, str]
    started_at: datetime | None
    completed_at: datetime | None
    applicability: list[RuleApplicability] = field(default_factory=list)
    findings: list[Finding] = field(default_factory=list)
    score: AuditScore | None = None
    validator_runs: list[ValidatorRun] = field(default_factory=list)
