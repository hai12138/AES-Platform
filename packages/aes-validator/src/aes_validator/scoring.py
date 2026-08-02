"""Versioned scoring policy for audit compliance."""

from __future__ import annotations

from aes_validator.model.enums import FindingStatus
from aes_validator.model.types import AuditScore, Finding, RuleApplicability
from aes_validator.version import SCORING_VERSION


class ScoringPolicy:
    """Computes MUST/SHOULD compliance, coverage and overall score."""

    def score(
        self,
        findings: list[Finding],
        applicability: list[RuleApplicability],
    ) -> AuditScore:
        applicable = [
            item for item in applicability if item.status.value == "APPLICABLE"
        ]
        must_rules = {item.rule_id for item in applicable if self._is_must(item)}
        should_rules = {item.rule_id for item in applicable if self._is_should(item)}

        by_rule: dict[str, list[Finding]] = {}
        for finding in findings:
            by_rule.setdefault(finding.rule_id, []).append(finding)

        def worst(rule_id: str) -> FindingStatus:
            statuses = [finding.status for finding in by_rule.get(rule_id, [])]
            if FindingStatus.ERROR in statuses:
                return FindingStatus.ERROR
            if FindingStatus.FAIL in statuses:
                return FindingStatus.FAIL
            if FindingStatus.REVIEW_REQUIRED in statuses:
                return FindingStatus.REVIEW_REQUIRED
            if FindingStatus.WARNING in statuses:
                return FindingStatus.WARNING
            if FindingStatus.NOT_CHECKED in statuses:
                return FindingStatus.NOT_CHECKED
            if FindingStatus.EXEMPTED in statuses:
                return FindingStatus.EXEMPTED
            if FindingStatus.PASS in statuses:
                return FindingStatus.PASS
            return FindingStatus.NOT_CHECKED

        must_failed = sum(1 for rule in must_rules if worst(rule) == FindingStatus.FAIL)
        must_passed = sum(1 for rule in must_rules if worst(rule) == FindingStatus.PASS)
        must_exempted = sum(1 for rule in must_rules if worst(rule) == FindingStatus.EXEMPTED)
        should_failed = sum(1 for rule in should_rules if worst(rule) == FindingStatus.FAIL)
        should_passed = sum(1 for rule in should_rules if worst(rule) == FindingStatus.PASS)
        should_exempted = sum(1 for rule in should_rules if worst(rule) == FindingStatus.EXEMPTED)
        review_required = sum(
            1
            for rule in must_rules | should_rules
            if worst(rule) == FindingStatus.REVIEW_REQUIRED
        )
        not_checked = sum(
            1
            for rule in must_rules | should_rules
            if worst(rule) in {FindingStatus.NOT_CHECKED, FindingStatus.ERROR}
        )
        validator_errors = sum(
            1 for rule in must_rules | should_rules if worst(rule) == FindingStatus.ERROR
        )
        not_applicable = sum(
            1
            for item in applicability
            if item.status.value in {"NOT_APPLICABLE", "BLOCKED"}
        )

        checked = must_rules | should_rules
        covered = checked - {rule for rule in checked if worst(rule) in {
            FindingStatus.NOT_CHECKED, FindingStatus.ERROR}}
        coverage = len(covered) / len(checked) if checked else 0.0

        must_score = must_passed / len(must_rules) if must_rules else 1.0
        should_score = should_passed / len(should_rules) if should_rules else 1.0
        overall = 0.6 * must_score + 0.4 * should_score
        if must_failed > 0:
            overall_status = "FAILED"
        elif review_required > 0 or not_checked > 0:
            overall_status = "REVIEW_REQUIRED"
        else:
            overall_status = "PASSED"

        return AuditScore(
            must_total=len(must_rules),
            must_passed=must_passed,
            must_failed=must_failed,
            must_exempted=must_exempted,
            should_total=len(should_rules),
            should_passed=should_passed,
            should_failed=should_failed,
            should_exempted=should_exempted,
            review_required=review_required,
            not_checked=not_checked,
            not_applicable=not_applicable,
            validator_errors=validator_errors,
            coverage=coverage,
            overall_score=overall,
            overall_status=overall_status,
            scoring_version=SCORING_VERSION,
        )

    @staticmethod
    def _is_must(item: RuleApplicability) -> bool:
        return item.rule_id.startswith("AES-") and item.rule_id not in _SHOULD_RULES

    @staticmethod
    def _is_should(item: RuleApplicability) -> bool:
        return item.rule_id in _SHOULD_RULES


_SHOULD_RULES = {"AES-100-001", "AES-700-002"}
