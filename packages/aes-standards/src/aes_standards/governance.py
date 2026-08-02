"""Governance: candidate review, promotion gates and rule lifecycle (S6)."""

from __future__ import annotations

import uuid
from dataclasses import replace
from datetime import datetime
from typing import Any

from aes_standards.errors import (
    CandidateNotFoundError,
    GovernanceBlockedError,
    RuleNotFoundError,
)
from aes_standards.evidence import StandardsEvidence, node_id_for
from aes_standards.model import (
    CandidateReviewStatus,
    EvidenceLevel,
    GenerationMethod,
    GovernanceReview,
    ReviewDecision,
    RuleLevel,
    RuleStatus,
    StandardRule,
    VerificationType,
)
from aes_standards.storage.repository import StandardsRepository


def _now() -> datetime:
    return datetime.now().astimezone().replace(tzinfo=None)


class GovernanceService:
    def __init__(
        self,
        repository: StandardsRepository,
        evidence: StandardsEvidence,
    ) -> None:
        self.repository = repository
        self.evidence = evidence

    # ------------------------------------------------------------- review
    def review_candidate(
        self,
        candidate_id: str,
        *,
        decision: str,
        reviewer_id: str,
        reason: str,
    ) -> dict[str, Any]:
        candidate = self.repository.get_candidate(candidate_id)
        if candidate is None:
            raise CandidateNotFoundError(candidate_id)
        decision_enum = ReviewDecision(decision)
        if decision_enum is ReviewDecision.ACCEPT:
            new_status = CandidateReviewStatus.ACCEPTED
        elif decision_enum is ReviewDecision.REJECT:
            new_status = CandidateReviewStatus.REJECTED
        elif decision_enum is ReviewDecision.SUPERSEDE:
            new_status = CandidateReviewStatus.SUPERSEDED
        else:
            new_status = CandidateReviewStatus.REVIEW_REQUIRED
        updated = replace(
            candidate,
            review_status=new_status,
            review_reason=reason,
            updated_at=_now(),
        )
        updated = replace(updated, content_hash=updated.hash_payload())
        self.repository.create_candidate(updated)
        review = GovernanceReview(
            review_id=f"rev:{uuid.uuid4().hex}",
            target_type="RULE_CANDIDATE",
            target_id=candidate_id,
            decision=decision_enum.value,
            reviewer_id=reviewer_id,
            reason=reason,
            evidence_level_before=candidate.evidence_level.value,
            evidence_level_after=updated.evidence_level.value,
            created_at=_now(),
        )
        self.repository.record_review(review)
        self.evidence.register_review(
            review=review,
            target_node=node_id_for("RuleCandidate", candidate_id),
        )
        return self.repository.get_candidate(candidate_id).to_dict()  # type: ignore[union-attr]

    # ------------------------------------------------------------ promote
    def promote(
        self,
        candidate_id: str,
        *,
        reviewer_id: str,
        reason: str,
        security_path: bool = False,
        security_approval: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        candidate = self.repository.get_candidate(candidate_id)
        if candidate is None:
            raise CandidateNotFoundError(candidate_id)
        if candidate.review_status is not CandidateReviewStatus.ACCEPTED:
            raise GovernanceBlockedError(
                f"candidate {candidate_id} must be ACCEPTED before promotion "
                f"(status {candidate.review_status.value})",
                details={"candidate_id": candidate_id},
            )
        issues = validate_promotion(
            evidence_level=candidate.evidence_level,
            proposed_status=candidate.proposed_status,
            proposed_level=candidate.proposed_level,
            security_path=security_path,
            security_approval=security_approval,
        )
        if issues:
            raise GovernanceBlockedError(
                f"promotion blocked for {candidate_id}: {'; '.join(issues)}",
                details={"candidate_id": candidate_id, "issues": issues},
            )

        rule_id = f"AES-{candidate.domain.split('-')[-1]}-{self.repository.next_rule_seq(candidate.domain):03d}"
        now = _now()
        provenance = {
            "source_blocks": [],
            "knowledge_atoms": candidate.source_knowledge,
            "experiments": candidate.source_experiments,
            "candidate_id": candidate_id,
            "author_type": (
                "MODEL_ASSISTED"
                if candidate.generation_method is GenerationMethod.MODEL_ASSISTED
                else "DERIVED_FROM_BOOK"
            ),
            "creation_reason": candidate.rationale,
            "evidence_gaps": candidate.evidence_assessment.detail.get("evidence_gaps", []),
            "review_status": candidate.review_status.value,
        }
        rule = StandardRule(
            rule_id=rule_id,
            rule_version="1.0.0",
            title=candidate.title,
            description=candidate.description or candidate.summary,
            level=candidate.proposed_level,
            status=candidate.proposed_status,
            category=candidate.category,
            domain=candidate.domain,
            scope="",
            applies_to=candidate.applies_to,
            requirement="; ".join(candidate.requirements),
            rationale=candidate.rationale,
            risk=candidate.risk_if_violated,
            remediation=candidate.remediation,
            verification=candidate.verification_spec,
            evidence_level=candidate.evidence_level,
            provenance=provenance,
            parameters=candidate.parameters,
            dependencies=candidate.dependencies,
            conflicts=candidate.conflicts,
            evidence_refs=candidate.source_experiments,
            candidate_refs=[candidate_id],
            maintainer="aes",
            reviewed_at=now,
        )
        content_hash = rule.hash_payload()
        rule = replace(rule, content_hash=content_hash)
        self.repository.create_rule(rule)
        self.repository.add_verification_spec(
            rule_id, rule.rule_version, rule.verification.to_dict()
        )
        for name, param in (rule.parameters or {}).items():
            if isinstance(param, dict):
                self.repository.add_rule_parameter(
                    rule_id,
                    rule.rule_version,
                    {"name": name, **param},
                )
        for dependency in rule.dependencies:
            self.repository.add_rule_dependency(
                rule_id, dependency.get("rule_id", ""), dependency.get("relation", "REQUIRES")
            )
        review = GovernanceReview(
            review_id=f"rev:{uuid.uuid4().hex}",
            target_type="RULE_CANDIDATE",
            target_id=candidate_id,
            decision=ReviewDecision.PROMOTE.value,
            reviewer_id=reviewer_id,
            reason=reason,
            evidence_level_before=candidate.evidence_level.value,
            evidence_level_after=rule.evidence_level.value,
            created_at=now,
        )
        self.repository.record_review(review)
        self.evidence.register_rule(
            rule=rule,
            candidate_id=candidate_id,
            version_node=True,
        )
        self.evidence.register_review(
            review=review,
            target_node=node_id_for("RuleCandidate", candidate_id),
        )
        return rule.to_dict()

    # ---------------------------------------------------------- lifecycle
    def deprecate(
        self,
        rule_id: str,
        *,
        reviewer_id: str,
        reason: str,
        deprecated_in: str = "AES-next",
    ) -> dict[str, Any]:
        rule = self.repository.get_rule(rule_id)
        if rule is None:
            raise RuleNotFoundError(rule_id)
        next_version = _bump_minor(rule.rule_version)
        updated = replace(
            rule,
            rule_version=next_version,
            status=RuleStatus.DEPRECATED,
            deprecated_in=deprecated_in,
            reviewed_at=_now(),
        )
        updated = replace(updated, content_hash=updated.hash_payload())
        self.repository.create_rule(updated)
        self.repository.record_review(
            GovernanceReview(
                review_id=f"rev:{uuid.uuid4().hex}",
                target_type="STANDARD_RULE",
                target_id=rule_id,
                decision=ReviewDecision.DEPRECATE.value,
                reviewer_id=reviewer_id,
                reason=reason,
                evidence_level_before=rule.evidence_level.value,
                evidence_level_after=updated.evidence_level.value,
                created_at=_now(),
            )
        )
        return updated.to_dict()

    def remove(
        self,
        rule_id: str,
        *,
        reviewer_id: str,
        reason: str,
        removed_in: str = "AES-next",
    ) -> dict[str, Any]:
        rule = self.repository.get_rule(rule_id)
        if rule is None:
            raise RuleNotFoundError(rule_id)
        dependents = self._dependents(rule_id)
        if dependents:
            raise GovernanceBlockedError(
                f"rule {rule_id} cannot be removed; dependents: {', '.join(dependents)}",
                details={"rule_id": rule_id, "dependents": dependents},
            )
        next_version = _bump_minor(rule.rule_version)
        updated = replace(
            rule,
            rule_version=next_version,
            status=RuleStatus.REMOVED,
            removed_in=removed_in,
            reviewed_at=_now(),
        )
        updated = replace(updated, content_hash=updated.hash_payload())
        self.repository.create_rule(updated)
        self.repository.record_review(
            GovernanceReview(
                review_id=f"rev:{uuid.uuid4().hex}",
                target_type="STANDARD_RULE",
                target_id=rule_id,
                decision=ReviewDecision.REMOVE.value,
                reviewer_id=reviewer_id,
                reason=reason,
                evidence_level_before=rule.evidence_level.value,
                evidence_level_after=updated.evidence_level.value,
                created_at=_now(),
            )
        )
        return updated.to_dict()

    def supersede_rule(
        self,
        rule_id: str,
        *,
        new_content: dict[str, Any],
        reviewer_id: str,
        reason: str,
    ) -> dict[str, Any]:
        rule = self.repository.get_rule(rule_id)
        if rule is None:
            raise RuleNotFoundError(rule_id)
        next_version = _bump_minor(rule.rule_version)
        base = rule.to_dict()
        base.update(new_content)
        base["rule_id"] = rule_id
        base["rule_version"] = next_version
        base["supersedes"] = [*rule.supersedes, rule.rule_version]
        updated = StandardRule.from_dict(base)
        updated = replace(updated, content_hash=updated.hash_payload(), reviewed_at=_now())
        self.repository.create_rule(updated)
        self.repository.record_review(
            GovernanceReview(
                review_id=f"rev:{uuid.uuid4().hex}",
                target_type="STANDARD_RULE",
                target_id=rule_id,
                decision=ReviewDecision.SUPERSEDE.value,
                reviewer_id=reviewer_id,
                reason=reason,
                evidence_level_before=rule.evidence_level.value,
                evidence_level_after=updated.evidence_level.value,
                created_at=_now(),
            )
        )
        return updated.to_dict()

    def _dependents(self, rule_id: str) -> list[str]:
        dependents: list[str] = []
        for rule in self.repository.list_rules():
            for dependency in rule.dependencies:
                if dependency.get("rule_id") == rule_id:
                    dependents.append(rule.rule_id)
        return dependents


def validate_promotion(
    *,
    evidence_level: EvidenceLevel,
    proposed_status: RuleStatus,
    proposed_level: RuleLevel,
    security_path: bool = False,
    security_approval: dict[str, Any] | None = None,
) -> list[str]:
    """Return promotion-gate issues (empty when the promotion is allowed)."""
    issues: list[str] = []
    if proposed_status is RuleStatus.STABLE and evidence_level not in (
        EvidenceLevel.E3,
        EvidenceLevel.E4,
    ):
        issues.append(f"STABLE requires E3/E4 evidence, got {evidence_level.value}")
    if proposed_level in (RuleLevel.MUST, RuleLevel.MUST_NOT) and evidence_level is not EvidenceLevel.E4:
        if not security_path:
            issues.append(f"MUST requires E4 evidence, got {evidence_level.value}")
    if evidence_level is EvidenceLevel.E0 and proposed_status is RuleStatus.STABLE:
        issues.append("E0 cannot become STABLE")
    if security_path:
        security_issues = _validate_security_approval(security_approval)
        issues.extend(security_issues)
    return issues


def _validate_security_approval(approval: dict[str, Any] | None) -> list[str]:
    if not approval:
        return ["security path requires a structured security approval"]
    required = (
        "threat_model",
        "deterministic_risk",
        "security_adr",
        "verification_strategy",
        "false_positive_analysis",
        "approved_by",
    )
    missing = [field for field in required if not approval.get(field)]
    if missing:
        return [f"security approval missing: {', '.join(missing)}"]
    return []


def _bump_minor(version: str) -> str:
    major, minor, _patch = (int(part) for part in version.split("."))
    return f"{major}.{minor + 1}.0"
