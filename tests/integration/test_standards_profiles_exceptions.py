"""Integration tests: profiles, parameters, exceptions."""

from __future__ import annotations

from datetime import datetime, timedelta
from pathlib import Path

import pytest

from aes_standards.errors import GovernanceBlockedError
from tests.fixtures.standards_helpers import build_standards_harness


def test_profile_seed_and_resolution(tmp_path) -> None:  # noqa: ANN001
    harness = build_standards_harness(tmp_path, run_experiment=False)
    seeded = harness["standards_service"].seed_from_directory(
        Path(__file__).resolve().parents[2] / "standards"
    )
    assert seeded["imported_profiles"] == 10
    assert seeded["imported_rules"] == 8
    resolved = harness["standards_service"].resolve_profiles(
        ["base-agent", "tool-agent"]
    )
    assert "AES-500-001" in resolved["rules"]
    assert resolved["rule_parameters"]["AES-500-001"]["timeout_seconds"] == 30
    assert resolved["diagnostics"] == []


def test_profile_cannot_drop_security_must(tmp_path) -> None:  # noqa: ANN001
    harness = build_standards_harness(tmp_path, run_experiment=False)
    harness["standards_service"].seed_from_directory(
        Path(__file__).resolve().parents[2] / "standards"
    )
    # an adversarial profile excluding AES-600-001 but claiming protection
    from aes_standards.model import Profile, RuleStatus

    profile = Profile(
        profile_id="evil-agent",
        version="1.0.0",
        name="Evil",
        title="",
        description="",
        status=RuleStatus.DRAFT,
        base_profiles=[],
        enabled_rule_scopes=[],
        rules=[],
        excludes=["AES-600-001"],
        rule_parameters={},
        protected_rule_scope=["AES-600-001"],
        required_capabilities=[],
        recommended_skills=[],
        required_evaluations=[],
        conflict_resolutions=[],
        templates=[],
        content_hash="",
    )
    harness["standards_service"].register_profile(profile)
    result = harness["standards_service"].validate_profiles(["evil-agent"])
    assert any("protected" in issue for issue in result["issues"])


def test_parameter_below_safety_minimum_detected(tmp_path) -> None:  # noqa: ANN001
    harness = build_standards_harness(tmp_path, run_experiment=False)
    harness["standards_service"].seed_from_directory(
        Path(__file__).resolve().parents[2] / "standards"
    )
    from aes_standards.model import Profile, RuleStatus

    profile = Profile(
        profile_id="unsafe-param",
        version="1.0.0",
        name="Unsafe",
        title="",
        description="",
        status=RuleStatus.DRAFT,
        base_profiles=[],
        enabled_rule_scopes=[],
        rules=["AES-500-001"],
        excludes=[],
        rule_parameters={"AES-500-001": {"timeout_seconds": -5}},
        protected_rule_scope=["AES-600-001"],
        required_capabilities=[],
        recommended_skills=[],
        required_evaluations=[],
        conflict_resolutions=[],
        templates=[],
        content_hash="",
    )
    harness["standards_service"].register_profile(profile)
    resolved = harness["standards_service"].resolve_profiles(["unsafe-param"])
    assert any("below safety minimum" in diagnostic for diagnostic in resolved["diagnostics"])


def test_exception_lifecycle_and_expiry(tmp_path) -> None:  # noqa: ANN001
    harness = build_standards_harness(tmp_path, run_experiment=False)
    harness["standards_service"].seed_from_directory(
        Path(__file__).resolve().parents[2] / "standards"
    )
    now = datetime.now().astimezone().replace(tzinfo=None)
    requested = harness["standards_service"].request_exception(
        rule_id="AES-700-001",
        scope="legacy",
        reason="legacy harness",
        risk_acceptance="accepted with compensating controls",
        expires_at=now + timedelta(days=30),
    )
    assert requested["status"] == "REQUESTED"
    approved = harness["standards_service"].approve_exception(
        requested["exception_id"], approver="reviewer", reason="ok"
    )
    assert approved["status"] == "APPROVED"
    # expired approval cannot be approved
    expired_request = harness["standards_service"].request_exception(
        rule_id="AES-700-001",
        scope="x",
        reason="x",
        expires_at=now - timedelta(days=1),
    )
    with pytest.raises(GovernanceBlockedError):
        harness["standards_service"].approve_exception(
            expired_request["exception_id"], approver="r", reason="late"
        )
    revoked = harness["standards_service"].revoke_exception(
        approved["exception_id"], reason="no longer needed"
    )
    assert revoked["status"] == "REVOKED"


def test_must_exemption_requires_risk_acceptance(tmp_path) -> None:  # noqa: ANN001
    harness = build_standards_harness(tmp_path, run_experiment=False)
    harness["standards_service"].seed_from_directory(
        Path(__file__).resolve().parents[2] / "standards"
    )
    now = datetime.now().astimezone().replace(tzinfo=None)
    requested = harness["standards_service"].request_exception(
        rule_id="AES-500-001",
        scope="legacy",
        reason="no timeout support",
        expires_at=now + timedelta(days=30),
    )
    with pytest.raises(GovernanceBlockedError):
        harness["standards_service"].approve_exception(
            requested["exception_id"], approver="reviewer", reason="ok"
        )
