"""Unit tests: promotion gates and lifecycle helpers."""

from __future__ import annotations

from aes_standards.governance import validate_promotion
from aes_standards.model import EvidenceLevel, RuleLevel, RuleStatus


def test_stable_requires_e3() -> None:
    issues = validate_promotion(
        evidence_level=EvidenceLevel.E1,
        proposed_status=RuleStatus.STABLE,
        proposed_level=RuleLevel.SHOULD,
    )
    assert issues


def test_must_requires_e4() -> None:
    issues = validate_promotion(
        evidence_level=EvidenceLevel.E3,
        proposed_status=RuleStatus.EXPERIMENTAL,
        proposed_level=RuleLevel.MUST,
    )
    assert issues


def test_e0_cannot_be_stable() -> None:
    issues = validate_promotion(
        evidence_level=EvidenceLevel.E0,
        proposed_status=RuleStatus.STABLE,
        proposed_level=RuleLevel.MAY,
    )
    assert issues


def test_valid_promotion_passes() -> None:
    issues = validate_promotion(
        evidence_level=EvidenceLevel.E3,
        proposed_status=RuleStatus.STABLE,
        proposed_level=RuleLevel.SHOULD,
    )
    assert issues == []


def test_security_path_requires_structured_approval() -> None:
    issues = validate_promotion(
        evidence_level=EvidenceLevel.E2,
        proposed_status=RuleStatus.EXPERIMENTAL,
        proposed_level=RuleLevel.MUST,
        security_path=True,
        security_approval=None,
    )
    assert issues
    complete = {
        "threat_model": "tm",
        "deterministic_risk": "risk",
        "security_adr": "adr",
        "verification_strategy": "ver",
        "false_positive_analysis": "fp",
        "approved_by": "human",
    }
    issues = validate_promotion(
        evidence_level=EvidenceLevel.E2,
        proposed_status=RuleStatus.EXPERIMENTAL,
        proposed_level=RuleLevel.MUST,
        security_path=True,
        security_approval=complete,
    )
    assert issues == []
