"""Integration tests: standards compiler and evidence levels."""

from __future__ import annotations

from aes_standards.model import CandidateReviewStatus, EvidenceLevel
from tests.fixtures.standards_helpers import build_standards_harness


def test_compiler_generates_candidates_from_accepted_atoms(tmp_path) -> None:  # noqa: ANN001
    harness = build_standards_harness(tmp_path)
    result = harness["standards_service"].compile()
    assert result["status"] == "COMPLETED"
    assert result["counts"]["created"] >= 1
    candidates = harness["standards_service"].candidates()
    assert candidates
    assert all(candidate["candidate_id"].startswith("CAND-") for candidate in candidates)


def test_compiler_is_idempotent(tmp_path) -> None:  # noqa: ANN001
    harness = build_standards_harness(tmp_path)
    first = harness["standards_service"].compile()
    second = harness["standards_service"].compile()
    assert second["reused_run"] is True
    assert first["output_hash"] == second["output_hash"]


def test_passed_experiment_elevates_evidence(tmp_path) -> None:  # noqa: ANN001
    harness = build_standards_harness(tmp_path, run_experiment=True)
    assert harness["experiment_result_status"] == "PASSED"
    harness["standards_service"].compile()
    candidates = harness["standards_service"].candidates()
    assert candidates
    levels = {candidate["evidence_level"] for candidate in candidates}
    assert EvidenceLevel.E3.value in levels


def test_model_assisted_candidate_never_automatic(tmp_path) -> None:  # noqa: ANN001
    from tests.fixtures.standards_helpers import FakeCandidateProvider

    harness = build_standards_harness(
        tmp_path, provider=FakeCandidateProvider(), run_experiment=True
    )
    harness["standards_service"].compile()
    candidates = harness["standards_service"].candidates()
    assert candidates
    model_candidates = [
        candidate
        for candidate in candidates
        if candidate["generation_method"] == "MODEL_ASSISTED"
    ]
    assert model_candidates
    for candidate in model_candidates:
        # model output must never decide level/status
        assert candidate["review_status"] in (
            CandidateReviewStatus.REVIEW_REQUIRED.value,
            CandidateReviewStatus.GENERATED.value,
        )
        assert candidate["evidence_level"] in (
            EvidenceLevel.E0.value,
            EvidenceLevel.E1.value,
            EvidenceLevel.E2.value,
            EvidenceLevel.E3.value,
        )


def test_candidates_without_sources_are_review_required(tmp_path) -> None:  # noqa: ANN001
    harness = build_standards_harness(tmp_path, run_experiment=False)
    harness["standards_service"].compile()
    # create a candidate manually with no source knowledge
    from aes_standards.model import (
        EvidenceAssessment,
        GenerationMethod,
        RuleCandidate,
        RuleLevel,
        RuleStatus,
        VerificationSpec,
        VerificationType,
    )
    from datetime import datetime

    candidate = RuleCandidate(
        candidate_id="CAND-999999999999",
        version=1,
        title="无来源候选",
        summary="",
        description="",
        proposed_level=RuleLevel.MAY,
        proposed_status=RuleStatus.DRAFT,
        category="test",
        domain="AES-100",
        rationale="本地研究",
        applies_to="",
        requirements=[],
        prohibited_behaviors=[],
        risk_if_violated="",
        remediation="",
        verification_spec=VerificationSpec(verification_type=VerificationType.MANUAL),
        source_knowledge=[],
        source_experiments=[],
        source_rules=[],
        evidence_level=EvidenceLevel.E0,
        evidence_assessment=EvidenceAssessment(evidence_level=EvidenceLevel.E0),
        generation_method=GenerationMethod.DETERMINISTIC,
        compiler_id="test",
        compiler_version="0.1.0",
        review_status=CandidateReviewStatus.REVIEW_REQUIRED,
        review_reason="缺少来源证据",
        created_at=datetime.now(),
        updated_at=datetime.now(),
    )
    from dataclasses import replace

    candidate = replace(candidate, content_hash=candidate.hash_payload())
    harness["standards_repository"].create_candidate(candidate)
    candidates = harness["standards_service"].candidates(status="REVIEW_REQUIRED")
    assert any(item["candidate_id"] == "CAND-999999999999" for item in candidates)


def test_rejected_candidate_not_silently_overwritten(tmp_path) -> None:  # noqa: ANN001
    harness = build_standards_harness(tmp_path)
    harness["standards_service"].compile()
    candidate = harness["standards_service"].candidates()[0]
    harness["standards_service"].reject(candidate["candidate_id"], reason="not applicable")
    rejected = harness["standards_service"].candidate(candidate["candidate_id"])
    assert rejected["review_status"] == "REJECTED"
    # recompile must not resurrect it
    harness["standards_service"].compile()
    again = harness["standards_service"].candidate(candidate["candidate_id"])
    assert again["review_status"] == "REJECTED"
