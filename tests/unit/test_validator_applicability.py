"""S8 rule applicability tests."""

from __future__ import annotations

from pathlib import Path

from aes_validator.applicability import RuleApplicabilityResolver
from aes_validator.model.enums import ApplicabilityStatus
from aes_validator.resolution import StandardResolver
from tests.fixtures.project_helpers import build_audit_harness


def test_applicability_profiles_and_scopes(tmp_path: Path) -> None:
    harness = build_audit_harness(tmp_path)
    resolver = StandardResolver(harness["standards_repository"])
    standard = resolver.resolve(user_profiles=["base-agent", "tool-agent"])
    applicability = RuleApplicabilityResolver(
        harness["standards_repository"]
    ).resolve_all(standard)
    by_rule = {item.rule_id: item for item in applicability}
    # base-agent scopes cover AES-200; tool-agent adds AES-500.
    assert by_rule["AES-200-001"].status == ApplicabilityStatus.APPLICABLE
    assert "base-agent" in by_rule["AES-200-001"].profile_ids
    assert by_rule["AES-500-001"].status == ApplicabilityStatus.APPLICABLE
    assert "tool-agent" in by_rule["AES-500-001"].profile_ids
    harness["handle"].close()


def test_applicability_rule_not_in_selected_profile(tmp_path: Path) -> None:
    harness = build_audit_harness(tmp_path)
    resolver = StandardResolver(harness["standards_repository"])
    standard = resolver.resolve(user_profiles=["base-agent"])
    applicability = RuleApplicabilityResolver(
        harness["standards_repository"]
    ).resolve_all(standard)
    by_rule = {item.rule_id: item for item in applicability}
    assert by_rule["AES-500-001"].status == ApplicabilityStatus.NOT_APPLICABLE
    harness["handle"].close()


def test_applicability_removed_rule_not_applicable(tmp_path: Path) -> None:
    harness = build_audit_harness(tmp_path)
    resolver = StandardResolver(harness["standards_repository"])
    standard = resolver.resolve(user_profiles=["base-agent", "tool-agent"])
    resolver_impl = RuleApplicabilityResolver(harness["standards_repository"])
    # Force a rule to REMOVED status and re-resolve applicability.
    rules = list(standard.rules)
    for rule in rules:
        if rule["rule_id"] == "AES-500-001":
            rule["status"] = "REMOVED"
    applicability = resolver_impl.resolve_all(standard)
    by_rule = {item.rule_id: item for item in applicability}
    assert by_rule["AES-500-001"].status == ApplicabilityStatus.NOT_APPLICABLE
    harness["handle"].close()
