"""Integration tests: review, promotion, lifecycle, release, migration."""

from __future__ import annotations

from pathlib import Path

import pytest

from aes_standards.errors import GovernanceBlockedError
from tests.fixtures.standards_helpers import build_standards_harness


def _promote_first_candidate(harness) -> dict:  # noqa: ANN001
    harness["standards_service"].compile()
    candidates = harness["standards_service"].candidates()
    accepted = None
    for candidate in candidates:
        accepted = harness["standards_service"].review(
            candidate["candidate_id"], decision="ACCEPT", reason="evidence ok"
        )
        try:
            rule = harness["standards_service"].promote(
                candidate["candidate_id"], reason="promote"
            )
            return rule
        except GovernanceBlockedError:
            continue
    if accepted is None:
        raise AssertionError("no candidates to review")
    raise AssertionError("no candidate could be promoted")


def test_review_promote_release_snapshot_flow(tmp_path) -> None:  # noqa: ANN001
    harness = build_standards_harness(tmp_path, run_experiment=True)
    rule = _promote_first_candidate(harness)
    assert rule["rule_id"].startswith("AES-")
    assert rule["status"] in ("STABLE", "EXPERIMENTAL", "PROPOSED")

    # import profiles then release
    seeded = harness["standards_service"].seed_from_directory(
        Path(__file__).resolve().parents[2] / "standards"
    )
    profiles = harness["standards_service"].list_profiles()
    assert len(profiles) >= 10

    release = harness["standards_service"].release(
        "1.0.0", title="AES 1.0.0", force=True
    )
    assert release["version"] == "1.0.0"
    snapshot = harness["standards_service"].snapshot("1.0.0")
    assert snapshot["content_hash"]
    # snapshot is immutable: re-release same version blocked
    with pytest.raises(Exception):
        harness["standards_service"].release("1.0.0", title="dup")


def test_must_promotion_blocked_without_e4(tmp_path) -> None:  # noqa: ANN001
    harness = build_standards_harness(tmp_path, run_experiment=False)
    harness["standards_service"].compile()
    candidate = harness["standards_service"].candidates()[0]
    harness["standards_service"].review(candidate["candidate_id"], decision="ACCEPT", reason="ok")
    # force proposed_level MUST on a low-evidence candidate via direct update
    from aes_standards.model import CandidateReviewStatus, RuleLevel
    from dataclasses import replace

    stored = harness["standards_repository"].get_candidate(candidate["candidate_id"])
    assert stored is not None
    forced = replace(
        stored,
        proposed_level=RuleLevel.MUST,
        review_status=CandidateReviewStatus.ACCEPTED,
    )
    forced = replace(forced, content_hash=forced.hash_payload())
    harness["standards_repository"].create_candidate(forced)
    with pytest.raises(GovernanceBlockedError):
        harness["standards_service"].promote(candidate["candidate_id"], reason="must")


def test_security_path_promotion(tmp_path) -> None:  # noqa: ANN001
    harness = build_standards_harness(tmp_path, run_experiment=False)
    harness["standards_service"].compile()
    candidates = harness["standards_service"].candidates()
    candidate = next(
        (item for item in candidates if item["domain"] == "AES-600"),
        candidates[0],
    )
    harness["standards_service"].review(candidate["candidate_id"], decision="ACCEPT", reason="ok")
    approval = {
        "threat_model": "threat model",
        "deterministic_risk": "risk",
        "security_adr": "ADR-0006",
        "verification_strategy": "static scan",
        "false_positive_analysis": "low",
        "approved_by": "security-reviewer",
    }
    rule = harness["standards_service"].promote(
        candidate["candidate_id"],
        reason="security path",
        security_path=True,
        security_approval=approval,
    )
    assert rule["rule_id"].startswith("AES-")


def test_deprecate_and_remove_lifecycle(tmp_path) -> None:  # noqa: ANN001
    harness = build_standards_harness(tmp_path, run_experiment=True)
    rule = _promote_first_candidate(harness)
    rule_id = rule["rule_id"]
    deprecated = harness["standards_service"].deprecate(rule_id, reason="obsolete")
    assert deprecated["status"] == "DEPRECATED"
    assert deprecated["rule_version"] != rule["rule_version"]
    removed = harness["standards_service"].remove(rule_id, reason="cleanup")
    assert removed["status"] == "REMOVED"


def test_rule_dependency_cycle_detected(tmp_path) -> None:  # noqa: ANN001
    harness = build_standards_harness(tmp_path, run_experiment=True)
    rule_a = _promote_first_candidate(harness)
    rule_b = _promote_first_candidate(harness)
    repository = harness["standards_repository"]
    # create cycle A requires B, B requires A
    repository.add_rule_dependency(rule_a["rule_id"], rule_b["rule_id"], "REQUIRES")
    repository.add_rule_dependency(rule_b["rule_id"], rule_a["rule_id"], "REQUIRES")
    cycle = harness["standards_service"].releases._dependency_cycle()
    assert cycle, "dependency cycle must be detected"


def test_release_blocked_by_unresolved_conflict(tmp_path) -> None:  # noqa: ANN001
    harness = build_standards_harness(tmp_path, run_experiment=True)
    rule = _promote_first_candidate(harness)
    harness["standards_repository"].add_rule_conflict(
        rule["rule_id"], "AES-999-999", "DIRECT_CONTRADICTION"
    )
    from aes_standards.errors import ReleaseBlockedError

    with pytest.raises(ReleaseBlockedError):
        harness["standards_service"].release("2.0.0", title="blocked")
    # force release still works with explicit override
    release = harness["standards_service"].release(
        "2.0.0", title="forced", force=True
    )
    assert release["version"] == "2.0.0"


def test_diff_and_migration_plan(tmp_path) -> None:  # noqa: ANN001
    harness = build_standards_harness(tmp_path, run_experiment=True)
    _promote_first_candidate(harness)
    harness["standards_service"].release("1.0.0", title="v1", force=True)
    _promote_first_candidate(harness)
    harness["standards_service"].release("1.1.0", title="v2", force=True)
    diff = harness["standards_service"].diff("1.0.0", "1.1.0")
    assert diff["changes"]
    plan = harness["standards_service"].migrate_plan("1.0.0", "1.1.0")
    assert plan["from_standard"] == "1.0.0"
    assert plan["to_standard"] == "1.1.0"
    assert "rollback" in plan
