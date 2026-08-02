"""StandardsService: orchestrates compiler, governance, profiles, releases."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path
from typing import Any

import yaml

from aes_experiments.evidence import ExperimentEvidence
from aes_knowledge.evidence import EvidenceGraph
from aes_standards.compiler import CandidateModelProvider, StandardsCompiler
from aes_standards.errors import StandardsError
from aes_standards.evidence import StandardsEvidence
from aes_standards.exceptions import ExceptionService
from aes_standards.governance import GovernanceService
from aes_standards.migration import MigrationService
from aes_standards.model import (
    Profile,
    RuleLevel,
    RuleStatus,
    StandardRule,
    VerificationSpec,
    VerificationType,
)
from aes_standards.profiles import ProfileService
from aes_standards.releases import ReleaseService
from aes_standards.storage.repository import StandardsRepository


class StandardsService:
    def __init__(
        self,
        *,
        repository: StandardsRepository,
        evidence: StandardsEvidence,
        model_provider: CandidateModelProvider | None = None,
    ) -> None:
        self.repository = repository
        self.evidence = evidence
        self.compiler = StandardsCompiler(
            repository,
            evidence=evidence,
            model_provider=model_provider,
        )
        self.governance = GovernanceService(repository, evidence)
        self.profiles = ProfileService(repository, evidence)
        self.exceptions = ExceptionService(repository, evidence)
        self.releases = ReleaseService(repository, evidence)
        self.migrations = MigrationService(repository, self.releases)

    # ------------------------------------------------------------ compiler
    def compile(
        self, *, incremental: bool = True, full_rebuild: bool = False
    ) -> dict[str, Any]:
        return self.compiler.compile(
            source_scope="all",
            incremental=incremental,
            full_rebuild=full_rebuild,
        )

    def candidates(
        self, *, status: str | None = None, domain: str | None = None
    ) -> list[dict[str, Any]]:
        return [
            candidate.to_dict()
            for candidate in self.repository.list_candidates(status=status, domain=domain)
        ]

    def candidate(self, candidate_id: str) -> dict[str, Any]:
        candidate = self.repository.get_candidate(candidate_id)
        if candidate is None:
            raise StandardsError(f"unknown candidate {candidate_id}")
        data = candidate.to_dict()
        data["sources"] = self.repository.candidate_sources(candidate_id)
        data["reviews"] = self.repository.reviews_for_target(
            "RULE_CANDIDATE", candidate_id
        )
        return data

    # ---------------------------------------------------------- governance
    def review(
        self,
        candidate_id: str,
        *,
        decision: str,
        reason: str,
    ) -> dict[str, Any]:
        return self.governance.review_candidate(
            candidate_id,
            decision=decision,
            reviewer_id="cli",
            reason=reason,
        )

    def reject(self, candidate_id: str, *, reason: str) -> dict[str, Any]:
        return self.governance.review_candidate(
            candidate_id,
            decision="REJECT",
            reviewer_id="cli",
            reason=reason,
        )

    def promote(
        self,
        candidate_id: str,
        *,
        reason: str,
        security_path: bool = False,
        security_approval: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        return self.governance.promote(
            candidate_id,
            reviewer_id="cli",
            reason=reason,
            security_path=security_path,
            security_approval=security_approval,
        )

    def inspect_rule(self, rule_id: str) -> dict[str, Any]:
        rule = self.repository.get_rule(rule_id)
        if rule is None:
            raise StandardsError(f"unknown rule {rule_id}")
        data = rule.to_dict()
        data["reviews"] = self.repository.reviews_for_target("STANDARD_RULE", rule_id)
        data["dependencies"] = self.repository.list_rule_dependencies(rule_id)
        return data

    def list_rules(
        self,
        *,
        status: str | None = None,
        domain: str | None = None,
        level: str | None = None,
    ) -> list[dict[str, Any]]:
        return [
            rule.to_dict()
            for rule in self.repository.list_rules(status=status, domain=domain, level=level)
        ]

    def deprecate(self, rule_id: str, *, reason: str) -> dict[str, Any]:
        return self.governance.deprecate(rule_id, reviewer_id="cli", reason=reason)

    def remove(self, rule_id: str, *, reason: str) -> dict[str, Any]:
        return self.governance.remove(rule_id, reviewer_id="cli", reason=reason)

    # ------------------------------------------------------------ profiles
    def register_profile(self, profile: Profile) -> dict[str, Any]:
        return self.profiles.register_profile(profile)

    def list_profiles(self) -> list[dict[str, Any]]:
        return self.profiles.list_profiles()

    def inspect_profile(self, profile_id: str) -> dict[str, Any]:
        return self.profiles.inspect(profile_id)

    def resolve_profiles(self, profile_ids: list[str]) -> dict[str, Any]:
        return self.profiles.resolve(profile_ids).to_dict()

    def validate_profiles(self, profile_ids: list[str]) -> dict[str, Any]:
        return self.profiles.validate(profile_ids)

    # ---------------------------------------------------------- exceptions
    def request_exception(self, **kwargs: Any) -> dict[str, Any]:
        return self.exceptions.request(**kwargs)

    def approve_exception(
        self, exception_id: str, *, approver: str, reason: str, higher_approval: bool = False
    ) -> dict[str, Any]:
        return self.exceptions.approve(
            exception_id,
            approver=approver,
            reason=reason,
            higher_approval=higher_approval,
        )

    def reject_exception(self, exception_id: str, *, reason: str) -> dict[str, Any]:
        return self.exceptions.reject(exception_id, reviewer="cli", reason=reason)

    def revoke_exception(self, exception_id: str, *, reason: str) -> dict[str, Any]:
        return self.exceptions.revoke(exception_id, reviewer="cli", reason=reason)

    def list_exceptions(self, rule_id: str | None = None) -> list[dict[str, Any]]:
        return self.exceptions.list(rule_id)

    # ------------------------------------------------------------- releases
    def validate(self) -> dict[str, Any]:
        issues: list[str] = []
        issues.extend(f"release: {issue}" for issue in self.releases.validate_pre_release())
        issues.extend(f"evidence: {issue}" for issue in self.evidence.validate())
        for profile in self.repository.list_profiles():
            result = self.profiles.validate([profile.profile_id])
            issues.extend(f"profile {profile.profile_id}: {issue}" for issue in result["issues"])
        return {"valid": not issues, "issues": issues}

    def release(
        self,
        version: str,
        *,
        title: str,
        description: str = "",
        rule_ids: list[str] | None = None,
        profile_ids: list[str] | None = None,
        force: bool = False,
    ) -> dict[str, Any]:
        return self.releases.create_release(
            version,
            title=title,
            description=description,
            rule_ids=rule_ids,
            profile_ids=profile_ids,
            force=force,
        )

    def snapshot(self, release_version: str) -> dict[str, Any]:
        return self.releases.snapshot(release_version)

    def diff(self, from_version: str, to_version: str) -> dict[str, Any]:
        return self.releases.diff(from_version, to_version)

    def migrate_plan(self, from_standard: str, to_standard: str) -> dict[str, Any]:
        return self.migrations.plan(from_standard, to_standard)

    def list_releases(self) -> list[dict[str, Any]]:
        return [release.to_dict() for release in self.repository.list_releases()]

    # -------------------------------------------------------------- seeding
    def seed_from_directory(self, standards_root: str | Path) -> dict[str, Any]:
        """Import initial profiles and rules from standards/ YAML files."""
        root = Path(standards_root)
        imported_profiles = 0
        imported_rules = 0
        errors: list[str] = []
        profiles_dir = root / "profiles"
        if profiles_dir.is_dir():
            for path in sorted(profiles_dir.glob("*.yaml")):
                try:
                    data = yaml.safe_load(path.read_text(encoding="utf-8"))
                    profile = Profile.from_dict(data)
                    if self.repository.get_profile(profile.profile_id) is None:
                        self.register_profile(profile)
                        imported_profiles += 1
                except Exception as exc:  # noqa: BLE001
                    errors.append(f"{path.name}: {exc}")
        rules_dir = root / "rules"
        if rules_dir.is_dir():
            for path in sorted(rules_dir.glob("*.yaml")):
                try:
                    data = yaml.safe_load(path.read_text(encoding="utf-8"))
                    rule = StandardRule.from_dict(data)
                    self._validate_seed_rule(rule)
                    if self.repository.get_rule(rule.rule_id) is None:
                        content_hash = rule.hash_payload()
                        rule = replace(rule, content_hash=content_hash)
                        self.repository.create_rule(rule)
                        self.repository.add_verification_spec(
                            rule.rule_id, rule.rule_version, rule.verification.to_dict()
                        )
                        self.evidence.register_rule(rule=rule, version_node=True)
                        imported_rules += 1
                except Exception as exc:  # noqa: BLE001
                    errors.append(f"{path.name}: {exc}")
        return {
            "imported_profiles": imported_profiles,
            "imported_rules": imported_rules,
            "errors": errors,
        }

    @staticmethod
    def _validate_seed_rule(rule: StandardRule) -> None:
        if rule.status is RuleStatus.STABLE and rule.evidence_level.value not in ("E3", "E4"):
            raise StandardsError(
                f"seed rule {rule.rule_id}: STABLE requires E3/E4, got {rule.evidence_level.value}"
            )
        if (
            rule.status is RuleStatus.STABLE
            and rule.level in (RuleLevel.MUST, RuleLevel.MUST_NOT)
            and rule.evidence_level.value != "E4"
        ):
            raise StandardsError(
                f"seed rule {rule.rule_id}: STABLE MUST requires E4"
            )
        if rule.verification.verification_type is VerificationType.SEMANTIC:
            raise StandardsError(
                f"seed rule {rule.rule_id}: semantic verification cannot be deterministic MUST"
            )
