"""S8 scoring policy invariants."""

from __future__ import annotations

from aes_validator.model.enums import ApplicabilityStatus, FindingStatus, Severity
from aes_validator.model.types import Finding, RuleApplicability
from aes_validator.scoring import ScoringPolicy


def _finding(rule_id: str, status: FindingStatus) -> Finding:
    return Finding(
        finding_id=f"f-{rule_id}",
        audit_id="A",
        rule_id=rule_id,
        rule_version="1.0.0",
        profile_ids=["base-agent"],
        validator_id="v",
        validator_version="1",
        status=status,
        severity=Severity.HIGH,
        confidence=0.8,
        title=rule_id,
        message="m",
        file="",
        start_line=None,
        end_line=None,
        start_column=None,
        end_column=None,
        evidence=[],
        evidence_hash="h",
        risk="",
        remediation="",
        exception="",
        related_findings=[],
        detected_at="now",
    )


def _applicable(rule_id: str) -> RuleApplicability:
    return RuleApplicability(
        rule_id=rule_id,
        rule_version="1.0.0",
        status=ApplicabilityStatus.APPLICABLE,
        reason="test",
    )


def test_not_checked_never_counts_as_pass() -> None:
    score = ScoringPolicy().score(
        findings=[
            _finding("AES-200-001", FindingStatus.NOT_CHECKED),
            _finding("AES-100-001", FindingStatus.PASS),
        ],
        applicability=[_applicable("AES-200-001"), _applicable("AES-100-001")],
    )
    assert score.must_passed == 0
    assert score.not_checked == 1
    assert score.coverage < 1.0


def test_review_required_not_counted_as_fail() -> None:
    score = ScoringPolicy().score(
        findings=[_finding("AES-200-001", FindingStatus.REVIEW_REQUIRED)],
        applicability=[_applicable("AES-200-001")],
    )
    assert score.must_failed == 0
    assert score.review_required == 1
    assert score.overall_status == "REVIEW_REQUIRED"


def test_blocking_must_fail_means_failed() -> None:
    score = ScoringPolicy().score(
        findings=[_finding("AES-200-001", FindingStatus.FAIL)],
        applicability=[_applicable("AES-200-001")],
    )
    assert score.must_failed == 1
    assert score.overall_status == "FAILED"


def test_not_applicable_excluded_from_denominator() -> None:
    score = ScoringPolicy().score(
        findings=[],
        applicability=[
            _applicable("AES-200-001"),
            RuleApplicability(
                rule_id="AES-500-001",
                rule_version="1.0.0",
                status=ApplicabilityStatus.NOT_APPLICABLE,
                reason="x",
            ),
        ],
    )
    assert score.must_total == 1
    assert score.not_applicable == 1


def test_validator_error_lowers_coverage() -> None:
    score = ScoringPolicy().score(
        findings=[_finding("AES-200-001", FindingStatus.ERROR)],
        applicability=[_applicable("AES-200-001")],
    )
    assert score.validator_errors == 1
    assert score.coverage == 0.0
