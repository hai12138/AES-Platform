"""Standard Resolution: lock -> project.yaml -> user -> active release."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from aes_standards.storage.repository import StandardsRepository
from aes_validator.errors import resolution_failure
from aes_validator.project_config import ProjectConfig, ProjectLock


@dataclass(frozen=True)
class ResolvedStandard:
    release_version: str
    snapshot_id: str
    snapshot_hash: str
    profile_ids: list[str]
    profile_versions: dict[str, str]
    rules: list[dict[str, Any]] = field(default_factory=list)
    rule_versions: dict[str, str] = field(default_factory=dict)
    exceptions: list[dict[str, Any]] = field(default_factory=list)
    parameters: dict[str, Any] = field(default_factory=dict)
    lock_hash: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "release_version": self.release_version,
            "snapshot_id": self.snapshot_id,
            "snapshot_hash": self.snapshot_hash,
            "profile_ids": self.profile_ids,
            "profile_versions": self.profile_versions,
            "rule_ids": [rule["rule_id"] for rule in self.rules],
            "rule_versions": self.rule_versions,
            "exception_ids": [exc["exception_id"] for exc in self.exceptions],
            "lock_hash": self.lock_hash,
        }


class StandardResolver:
    """Resolve the exact standard version bound to an audit."""

    def __init__(self, standards_repository: StandardsRepository) -> None:
        self.repository = standards_repository

    def resolve(
        self,
        *,
        lock: ProjectLock | None = None,
        project_config: ProjectConfig | None = None,
        user_release: str = "",
        user_profiles: list[str] | None = None,
    ) -> ResolvedStandard:
        lock = lock or ProjectLock()
        project_config = project_config or ProjectConfig(project_id="")

        release_version = (
            lock.standard_release
            or project_config.report_policy.get("standard_release", "")
            or user_release
        )
        release = None
        if release_version:
            release = self.repository.get_release(release_version)
            if release is None:
                raise resolution_failure(
                    f"standard release {release_version!r} not found"
                )
        else:
            releases = self.repository.list_releases()
            active = [
                item
                for item in releases
                if getattr(item, "status", None)
                and str(getattr(item, "status", "")).upper() in {"RELEASED", "STABLE"}
            ]
            active = active or releases
            if not active:
                raise resolution_failure(
                    "no standard release available; run `aes standard release` first"
                )
            release = active[-1]
            release_version = release.version

        snapshot = None
        if lock.standard_snapshot:
            snapshot = self.repository.get_snapshot(lock.standard_snapshot)
        if snapshot is None and release.snapshot_id:
            snapshot = self.repository.get_snapshot(release.snapshot_id)
        if snapshot is None:
            raise resolution_failure(
                f"standard snapshot unavailable for release {release_version}"
            )

        profile_ids = user_profiles or project_config.profiles or lock.profile_versions.keys()  # type: ignore[assignment]
        profile_ids = list(profile_ids)
        if not profile_ids:
            profile_ids = ["base-agent"]
        profile_versions: dict[str, str] = {}
        for profile_id in profile_ids:
            profile = self.repository.get_profile(profile_id)
            if profile is None:
                raise resolution_failure(f"unknown profile {profile_id}")
            profile_versions[profile_id] = profile.version

        # Rules from the immutable snapshot; fall back to live registry only
        # when the snapshot does not embed rules.
        rules: list[dict[str, Any]] = []
        snapshot_rules = snapshot.rules if isinstance(snapshot.rules, list) else []
        if snapshot_rules:
            for rule_data in snapshot_rules:
                if isinstance(rule_data, dict) and rule_data.get("rule_id"):
                    rules.append(rule_data)
        else:
            for rule_id in release.rule_ids or []:
                rule = self.repository.get_rule(rule_id)
                if rule is not None:
                    rules.append(_rule_to_dict(rule))
        if not rules:
            for rule in self.repository.list_rules():
                rules.append(_rule_to_dict(rule))

        rule_versions = dict(lock.rule_versions)
        for rule_data in rules:
            rule_versions.setdefault(rule_data["rule_id"], rule_data.get("rule_version", "1.0.0"))

        exceptions = [
            _exception_to_dict(exc)
            for exc in self.repository.list_exceptions()
            if exc.is_active()
        ]
        parameters: dict[str, Any] = {}
        for rule_data in rules:
            rule_parameters = rule_data.get("parameters", {})
            if isinstance(rule_parameters, dict):
                for rule_id, values in rule_parameters.items():
                    if isinstance(values, dict):
                        parameters[rule_id] = values
        # Profile parameter overrides.
        for profile_id in profile_ids:
            profile = self.repository.get_profile(profile_id)
            if profile is None:
                continue
            for rule_id, values in (profile.rule_parameters or {}).items():
                current = parameters.setdefault(rule_id, {})
                if isinstance(values, dict):
                    current.update(values)
        # Project/lock parameter overrides.
        parameters.update(lock.parameters or {})
        parameters.update(project_config.parameter_overrides or {})

        return ResolvedStandard(
            release_version=release_version,
            snapshot_id=snapshot.snapshot_id,
            snapshot_hash=snapshot.content_hash,
            profile_ids=profile_ids,
            profile_versions=profile_versions,
            rules=rules,
            rule_versions=rule_versions,
            exceptions=exceptions,
            parameters=parameters,
            lock_hash=lock.content_hash,
        )


def _rule_to_dict(rule) -> dict[str, Any]:
    verification = getattr(rule, "verification", {})
    if hasattr(verification, "to_dict"):
        verification = verification.to_dict()
    elif hasattr(verification, "__dict__"):
        verification = vars(verification)
    return {
        "rule_id": rule.rule_id,
        "rule_version": rule.rule_version,
        "title": rule.title,
        "description": rule.description,
        "level": rule.level.value if hasattr(rule.level, "value") else str(rule.level),
        "status": rule.status.value if hasattr(rule.status, "value") else str(rule.status),
        "category": rule.category,
        "domain": rule.domain,
        "scope": rule.scope,
        "applies_to": rule.applies_to,
        "requirement": rule.requirement,
        "rationale": rule.rationale,
        "risk": rule.risk,
        "remediation": rule.remediation,
        "verification": verification or {},
        "evidence_level": rule.evidence_level.value
        if hasattr(rule.evidence_level, "value")
        else str(rule.evidence_level),
        "parameters": rule.parameters or {},
    }


def _exception_to_dict(exc) -> dict[str, Any]:
    return {
        "exception_id": exc.exception_id,
        "rule_id": exc.rule_id,
        "rule_version": exc.rule_version,
        "scope": exc.scope,
        "reason": exc.reason,
        "risk_acceptance": exc.risk_acceptance,
        "approved_by": exc.approved_by,
        "status": exc.status.value if hasattr(exc.status, "value") else str(exc.status),
        "project_id": exc.project_id,
        "profile_id": exc.profile_id,
    }
