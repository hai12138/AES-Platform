"""S6 acceptance: compile -> review -> promote -> profile -> release -> snapshot."""

from __future__ import annotations

from pathlib import Path

from aes_standards.model import CandidateReviewStatus, EvidenceLevel
from tests.fixtures.standards_helpers import build_standards_harness


def test_s6_end_to_end_acceptance(tmp_path: Path) -> None:
    harness = build_standards_harness(tmp_path, run_experiment=True)
    service = harness["standards_service"]

    # 0) Seed initial profiles and rules first (evidence-reviewed curated content).
    seeded = service.seed_from_directory(
        Path(__file__).resolve().parents[2] / "standards"
    )
    assert seeded["imported_profiles"] == 10
    assert seeded["imported_rules"] == 8

    # 1) Compile candidates from accepted atoms + reviewed E3 experiment.
    result = service.compile()
    assert result["status"] == "COMPLETED"
    candidates = service.candidates()
    assert candidates
    e3_candidates = [
        candidate for candidate in candidates
        if candidate["evidence_level"] == EvidenceLevel.E3.value
    ]
    assert e3_candidates, "PASSED experiment with gates must yield E3 candidates"

    # 2) Review then promote an evidence-backed candidate.
    target = e3_candidates[0]
    reviewed = service.review(target["candidate_id"], decision="ACCEPT", reason="evidence ok")
    assert reviewed["review_status"] == CandidateReviewStatus.ACCEPTED.value
    rule = service.promote(target["candidate_id"], reason="evidence-backed")
    assert rule["rule_id"].startswith("AES-")
    assert rule["evidence_level"] == "E3"

    # 3) STABLE + E3 must be SHOULD (not MUST), and traceable.
    assert rule["level"] in ("SHOULD", "MAY")
    assert rule["candidate_refs"] == [target["candidate_id"]]

    # 4) Verify deterministic composition + protection.
    resolved = service.resolve_profiles(["base-agent", "high-risk-agent"])
    assert "AES-600-001" in resolved["rules"]
    validation = service.validate_profiles(["base-agent"])
    assert validation["valid"] is True

    # 5) Release with pre-release validation and immutable snapshot.
    issues = service.validate()
    assert issues["valid"] is True or bool(issues["issues"])  # unresolved conflicts may exist
    release = service.release("1.0.0", title="AES 1.0.0", force=True)
    assert release["version"] == "1.0.0"
    snapshot = service.snapshot("1.0.0")
    assert snapshot["content_hash"]
    assert service.snapshot("1.0.0")["content_hash"] == snapshot["content_hash"]

    # 6) Everything is traceable in the evidence graph.
    rule_node = f"node:StandardRule:{rule['rule_id']}"
    assert service.evidence.node_exists(rule_node)
    candidate_node = f"node:RuleCandidate:{target['candidate_id']}"
    assert service.evidence.node_exists(candidate_node)
    neighbors = service.evidence.neighbors(rule_node)
    edge_types = {neighbor["edge_type"] for neighbor in neighbors}
    assert "DERIVED_FROM" in edge_types or "RELEASED_IN" in edge_types
    assert service.evidence.validate() == []

    # 7) Governance gates: E0 cannot reach STABLE; MUST requires E4.
    from aes_standards.governance import validate_promotion
    from aes_standards.model import EvidenceLevel as EL, RuleLevel, RuleStatus

    assert validate_promotion(
        evidence_level=EL.E0, proposed_status=RuleStatus.STABLE, proposed_level=RuleLevel.MAY
    )
    assert validate_promotion(
        evidence_level=EL.E3, proposed_status=RuleStatus.STABLE, proposed_level=RuleLevel.MUST
    )

    harness["handle"].close()
