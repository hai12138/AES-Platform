"""Profile registry, inheritance, composition and parameter resolution (S6)."""

from __future__ import annotations

from dataclasses import replace
from datetime import datetime
from typing import Any

from aes_standards.errors import GovernanceBlockedError, ProfileNotFoundError
from aes_standards.evidence import StandardsEvidence, node_id_for
from aes_standards.model import Profile, ProfileResolved, RuleLevel, RuleStatus
from aes_standards.storage.repository import StandardsRepository


def _now() -> datetime:
    return datetime.now().astimezone().replace(tzinfo=None)


class ProfileService:
    def __init__(
        self,
        repository: StandardsRepository,
        evidence: StandardsEvidence,
    ) -> None:
        self.repository = repository
        self.evidence = evidence

    def register_profile(self, profile: Profile) -> dict[str, Any]:
        content_hash = profile.hash_payload()
        profile = replace(profile, content_hash=content_hash)
        self.repository.create_profile(profile)
        self.evidence.register_profile(profile=profile)
        for rule_id in profile.rules:
            self.evidence.register_rule_profile_link(rule_id, profile.profile_id)
        return profile.to_dict()

    def list_profiles(self) -> list[dict[str, Any]]:
        return [profile.to_dict() for profile in self.repository.list_profiles()]

    def inspect(self, profile_id: str) -> dict[str, Any]:
        profile = self.repository.get_profile(profile_id)
        if profile is None:
            raise ProfileNotFoundError(profile_id)
        data = profile.to_dict()
        data["resolved"] = self.resolve([profile_id]).to_dict()
        return data

    def resolve(self, profile_ids: list[str]) -> ProfileResolved:
        """Deterministic expansion: base agents first, derived after."""
        profiles = [self._get(profile_id) for profile_id in profile_ids]
        diagnostics: list[str] = []
        ordered: list[Profile] = []
        seen: set[str] = set()
        for profile in profiles:
            self._expand(profile, ordered, seen, diagnostics)

        rule_set: list[str] = []
        seen_rules: set[str] = set()
        parameters: dict[str, dict[str, Any]] = {}
        for profile in ordered:
            for rule_id in profile.rules:
                if rule_id not in seen_rules:
                    rule_set.append(rule_id)
                    seen_rules.add(rule_id)
            for rule_id, rule_parameters in profile.rule_parameters.items():
                parameters.setdefault(rule_id, {}).update(rule_parameters)

        # Add rules from enabled scopes (not explicitly listed).
        scope_rules = self._rules_in_scopes([p.enabled_rule_scopes for p in ordered])
        for rule_id in scope_rules:
            if rule_id not in seen_rules:
                rule_set.append(rule_id)
                seen_rules.add(rule_id)

        # Respect explicit excludes (but never protected AES-600 MUSTs).
        protected = set()
        for profile in ordered:
            protected.update(profile.protected_rule_scope)
        for profile in ordered:
            for excluded in profile.excludes:
                if excluded in protected:
                    diagnostics.append(
                        f"excluded {excluded} is protected; exclusion ignored"
                    )
                    continue
                if excluded in seen_rules:
                    rule_set.remove(excluded)
                    seen_rules.remove(excluded)

        # Apply rule-level parameter defaults for overridden rules.
        for rule_id, overrides in parameters.items():
            rule = self.repository.get_rule(rule_id)
            if rule is None:
                diagnostics.append(f"parameter override for unknown rule {rule_id}")
                continue
            rule_params = dict(rule.parameters)
            for name, value in overrides.items():
                param_schema = rule_params.get(name, {})
                if isinstance(param_schema, dict):
                    minimum = param_schema.get("minimum")
                    if minimum is not None and _numeric(value) < _numeric(minimum):
                        diagnostics.append(
                            f"parameter {rule_id}.{name}={value} below safety minimum {minimum}"
                        )
            parameters[rule_id] = overrides
        return ProfileResolved(
            profile_ids=profile_ids,
            rules=rule_set,
            rule_parameters=parameters,
            diagnostics=diagnostics,
        )

    def validate(self, profile_ids: list[str]) -> dict[str, Any]:
        resolved = self.resolve(profile_ids)
        issues = list(resolved.diagnostics)
        rules = [self.repository.get_rule(rule_id) for rule_id in resolved.rules]
        existing = [rule for rule in rules if rule is not None]
        if len(existing) != len(resolved.rules):
            missing = set(resolved.rules) - {rule.rule_id for rule in existing}
            issues.append(f"missing rules: {', '.join(sorted(missing))}")
        security_rules = [
            rule.rule_id
            for rule in existing
            if rule.domain == "AES-600"
            and rule.level in (RuleLevel.MUST, RuleLevel.MUST_NOT)
            and rule.status not in (RuleStatus.REMOVED,)
        ]
        protected = set()
        for profile_id in profile_ids:
            profile = self._get(profile_id)
            protected.update(profile.protected_rule_scope)
        for rule_id in security_rules:
            if rule_id not in resolved.rules:
                issues.append(f"profile combination drops security rule {rule_id}")
        return {"valid": not issues, "issues": issues, "rules": resolved.rules}

    def _get(self, profile_id: str) -> Profile:
        profile = self.repository.get_profile(profile_id)
        if profile is None:
            raise ProfileNotFoundError(profile_id)
        return profile

    def _expand(
        self,
        profile: Profile,
        ordered: list[Profile],
        seen: set[str],
        diagnostics: list[str],
    ) -> None:
        if profile.profile_id in seen:
            return
        seen.add(profile.profile_id)
        for base_id in profile.base_profiles:
            try:
                base = self._get(base_id)
            except ProfileNotFoundError:
                diagnostics.append(f"profile {profile.profile_id} references unknown base {base_id}")
                continue
            self._expand(base, ordered, seen, diagnostics)
        ordered.append(profile)

    def _rules_in_scopes(self, scopes: list[list[str]]) -> list[str]:
        scopes_flat = {scope for group in scopes for scope in group}
        rules = self.repository.list_rules(status=RuleStatus.STABLE.value)
        return sorted(
            rule.rule_id
            for rule in rules
            if rule.domain in scopes_flat or not scopes_flat
        )


def _numeric(value: Any) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return 0.0
