"""Rule applicability: profile, scope, preconditions, exceptions."""

from __future__ import annotations

from typing import Any

from aes_standards.storage.repository import StandardsRepository
from aes_validator.model.enums import ApplicabilityStatus
from aes_validator.model.types import RuleApplicability
from aes_validator.resolution import ResolvedStandard


class RuleApplicabilityResolver:
    def __init__(self, standards_repository: StandardsRepository) -> None:
        self.repository = standards_repository

    def resolve_all(
        self,
        standard: ResolvedStandard,
    ) -> list[RuleApplicability]:
        # Build the enabled rule set per profile from the registry.
        profile_rule_sets: dict[str, set[str]] = {}
        profile_scopes: dict[str, set[str]] = {}
        for profile_id in standard.profile_ids:
            profile = self.repository.get_profile(profile_id)
            if profile is None:
                continue
            profile_rule_sets[profile_id] = set(profile.rules or [])
            profile_scopes[profile_id] = set(profile.enabled_rule_scopes or [])

        active_exceptions = {
            exc["rule_id"]: exc for exc in standard.exceptions
        }
        applicability: list[RuleApplicability] = []
        for rule in standard.rules:
            rule_id = rule["rule_id"]
            profile_ids: list[str] = []
            reasons: list[str] = []
            for profile_id in standard.profile_ids:
                included = (
                    rule_id in profile_rule_sets.get(profile_id, set())
                    or rule["domain"] in profile_scopes.get(profile_id, set())
                )
                if included:
                    profile_ids.append(profile_id)
                    reasons.append(f"enabled by {profile_id}")
            if not profile_ids:
                applicability.append(
                    RuleApplicability(
                        rule_id=rule_id,
                        rule_version=rule.get("rule_version", "1.0.0"),
                        status=ApplicabilityStatus.NOT_APPLICABLE,
                        reason="not enabled by any selected profile",
                    )
                )
                continue
            if rule.get("status") == "REMOVED":
                applicability.append(
                    RuleApplicability(
                        rule_id=rule_id,
                        rule_version=rule.get("rule_version", "1.0.0"),
                        status=ApplicabilityStatus.NOT_APPLICABLE,
                        reason="rule status REMOVED",
                        profile_ids=profile_ids,
                    )
                )
                continue
            # Preconditions: if the rule declares applies_to profiles not in the
            # selected set, static resolution cannot decide -> REVIEW_REQUIRED.
            applies_to = str(rule.get("applies_to", "") or "")
            if applies_to and applies_to != "all":
                targets = {part.strip() for part in applies_to.split(",") if part.strip()}
                known = {"all", "agent", "agent-projects", "tool-agent", "rag-agent",
                         "knowledge-agent", "knowledge-systems", "experiment-evaluation",
                         "governance", "project-governance", "tool-integration",
                         "security-permissions", "evaluation"}
                unknown = targets - known
                if unknown:
                    applicability.append(
                        RuleApplicability(
                            rule_id=rule_id,
                            rule_version=rule.get("rule_version", "1.0.0"),
                            status=ApplicabilityStatus.REVIEW_REQUIRED,
                            reason=f"applies_to targets unknown: {sorted(unknown)}",
                            profile_ids=profile_ids,
                        )
                    )
                    continue
            applicability.append(
                RuleApplicability(
                    rule_id=rule_id,
                    rule_version=rule.get("rule_version", "1.0.0"),
                    status=ApplicabilityStatus.APPLICABLE,
                    reason="; ".join(reasons),
                    profile_ids=profile_ids,
                    evidence=(
                        f"exception active: {active_exceptions[rule_id]['reason']}"
                        if rule_id in active_exceptions
                        else ""
                    ),
                )
            )
        return applicability
