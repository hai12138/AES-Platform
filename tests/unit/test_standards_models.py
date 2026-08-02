"""Unit tests: standards model basics, semver, diff classification."""

from __future__ import annotations

import pytest

from aes_standards.errors import ReleaseBlockedError
from aes_standards.model import (
    EvidenceAssessment,
    EvidenceLevel,
    GenerationMethod,
    RuleCandidate,
    RuleLevel,
    RuleStatus,
    VerificationSpec,
    VerificationType,
)
from aes_standards.releases import classify_change, parse_semver, semver_impact


def test_candidate_hash_deterministic() -> None:
    candidate = RuleCandidate(
        candidate_id="CAND-000000000001",
        version=1,
        title="测试规则",
        summary="",
        description="",
        proposed_level=RuleLevel.SHOULD,
        proposed_status=RuleStatus.PROPOSED,
        category="test",
        domain="AES-100",
        rationale="理由",
        applies_to="",
        requirements=["要求"],
        prohibited_behaviors=[],
        risk_if_violated="",
        remediation="",
        verification_spec=VerificationSpec(verification_type=VerificationType.MANUAL),
        source_knowledge=["KA-1"],
        source_experiments=[],
        source_rules=[],
        evidence_level=EvidenceLevel.E1,
        evidence_assessment=EvidenceAssessment(evidence_level=EvidenceLevel.E1),
        generation_method=GenerationMethod.DETERMINISTIC,
        compiler_id="standards-compiler",
        compiler_version="0.1.0",
    )
    assert candidate.hash_payload() == candidate.hash_payload()


def test_semver_parse_and_impact() -> None:
    assert parse_semver("1.0.0") == (1, 0, 0)
    with pytest.raises(ReleaseBlockedError):
        parse_semver("1.0")
    assert semver_impact("1.0.0", "2.0.0")["impact"] == "MAJOR"
    assert semver_impact("1.0.0", "1.1.0")["impact"] == "MINOR"
    assert semver_impact("1.0.0", "1.0.1")["impact"] == "PATCH"


def test_classify_change_kinds() -> None:
    assert classify_change(None, {"rule_id": "x"}).value == "ADDED"
    assert classify_change({"rule_id": "x"}, None).value == "REMOVED"
    assert classify_change({"level": "SHOULD"}, {"level": "MUST"}).value == "LEVEL_CHANGED"
    assert (
        classify_change({"parameters": {"a": 1}}, {"parameters": {"a": 2}}).value
        == "PARAMETER_CHANGED"
    )
    assert (
        classify_change({"requirement": "a"}, {"requirement": "b"}).value
        == "MODIFIED_BREAKING"
    )
    assert (
        classify_change({"requirement": "a"}, {"requirement": "a"}).value
        == "MODIFIED_NON_BREAKING"
    )


def test_domains_registry_has_14() -> None:
    from aes_standards.domains import DOMAINS, infer_domain

    assert len(DOMAINS) == 14
    assert infer_domain("工具调用必须设置超时") == "AES-500"
    assert infer_domain("凭据不得硬编码") == "AES-600"
