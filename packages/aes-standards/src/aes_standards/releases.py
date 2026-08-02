"""Standard releases, immutable snapshots, version diff and impact (S6)."""

from __future__ import annotations

import hashlib
import json
import uuid
from dataclasses import replace
from datetime import datetime
from typing import Any

from aes_standards.errors import ReleaseBlockedError
from aes_standards.evidence import StandardsEvidence, node_id_for
from aes_standards.model import (
    ChangeKind,
    ReleaseStatus,
    RuleLevel,
    RuleStatus,
    StandardRelease,
    StandardSnapshot,
)
from aes_standards.storage.repository import StandardsRepository


def _now() -> datetime:
    return datetime.now().astimezone().replace(tzinfo=None)


def _sha256(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def parse_semver(version: str) -> tuple[int, int, int]:
    parts = version.split(".")
    if len(parts) != 3:
        raise ReleaseBlockedError(f"invalid semantic version {version!r}")
    try:
        return tuple(int(part) for part in parts)  # type: ignore[return-value]
    except ValueError as exc:
        raise ReleaseBlockedError(
            f"invalid semantic version {version!r}", details={"version": version}
        ) from exc


def classify_change(
    before: dict[str, Any] | None,
    after: dict[str, Any] | None,
) -> ChangeKind:
    if before is None and after is not None:
        return ChangeKind.ADDED
    if before is not None and after is None:
        return ChangeKind.REMOVED
    if before is None or after is None:
        return ChangeKind.MODIFIED_NON_BREAKING
    if before.get("status") == "DEPRECATED" and after.get("status") == "REMOVED":
        return ChangeKind.REMOVED
    if before.get("status") == "DEPRECATED" and after.get("status") != "DEPRECATED":
        return ChangeKind.MODIFIED_BREAKING
    if before.get("level") != after.get("level"):
        return ChangeKind.LEVEL_CHANGED
    if before.get("scope") != after.get("scope"):
        return ChangeKind.SCOPE_CHANGED
    if before.get("parameters") != after.get("parameters"):
        return ChangeKind.PARAMETER_CHANGED
    if before.get("requirement") != after.get("requirement"):
        return ChangeKind.MODIFIED_BREAKING
    return ChangeKind.MODIFIED_NON_BREAKING


def semver_impact(before: str, after: str) -> dict[str, Any]:
    before_ver = parse_semver(before)
    after_ver = parse_semver(after)
    if after_ver[0] > before_ver[0]:
        kind = "MAJOR"
    elif after_ver[1] > before_ver[1]:
        kind = "MINOR"
    else:
        kind = "PATCH"
    return {
        "from": before,
        "to": after,
        "impact": kind,
        "breaking": kind == "MAJOR",
    }


class ReleaseService:
    def __init__(
        self,
        repository: StandardsRepository,
        evidence: StandardsEvidence,
    ) -> None:
        self.repository = repository
        self.evidence = evidence

    def validate_pre_release(self) -> list[str]:
        issues: list[str] = []
        for conflict in self.repository.list_rule_conflicts():
            if conflict["resolution_status"] == "OPEN":
                issues.append(
                    f"unresolved conflict {conflict['rule_id']} <-> "
                    f"{conflict['conflicts_with']} ({conflict['conflict_type']})"
                )
        cycle = self._dependency_cycle()
        if cycle:
            issues.append(f"dependency cycle: {' -> '.join(cycle)}")
        for rule in self.repository.list_rules(status=RuleStatus.STABLE.value):
            if rule.evidence_level.value in ("E0", "E1", "E2"):
                issues.append(
                    f"STABLE rule {rule.rule_id} has insufficient evidence "
                    f"{rule.evidence_level.value}"
                )
            if rule.level in (RuleLevel.MUST, RuleLevel.MUST_NOT) and rule.evidence_level.value != "E4":
                issues.append(f"MUST rule {rule.rule_id} lacks E4 evidence")
        return issues

    def create_release(
        self,
        version: str,
        *,
        title: str,
        description: str = "",
        rule_ids: list[str] | None = None,
        profile_ids: list[str] | None = None,
        force: bool = False,
    ) -> dict[str, Any]:
        parse_semver(version)
        issues = self.validate_pre_release()
        if issues and not force:
            raise ReleaseBlockedError(
                f"release {version} blocked: {'; '.join(issues)}",
                details={"issues": issues},
            )
        if self.repository.get_release(version) is not None:
            raise ReleaseBlockedError(f"release {version} already exists")
        rules = self.repository.list_rules(status=RuleStatus.STABLE.value)
        if rule_ids:
            rules = [rule for rule in rules if rule.rule_id in rule_ids]
        profiles = self.repository.list_profiles()
        if profile_ids:
            profiles = [profile for profile in profiles if profile.profile_id in profile_ids]

        snapshot = StandardSnapshot(
            snapshot_id=f"SNAP-{uuid.uuid4().hex[:12]}",
            release_version=version,
            rules=[rule.to_dict() for rule in rules],
            profiles=[profile.to_dict() for profile in profiles],
            content_hash="",
            created_at=_now(),
        )
        content_hash = _sha256(
            json.dumps(snapshot.to_dict(), ensure_ascii=False, sort_keys=True, default=str)
        )
        snapshot = replace(snapshot, content_hash=content_hash)
        self.repository.create_snapshot(snapshot)
        release = StandardRelease(
            release_id=f"REL-{version}",
            version=version,
            title=title,
            description=description,
            status=ReleaseStatus.RELEASED,
            rule_ids=[rule.rule_id for rule in rules],
            profile_ids=[profile.profile_id for profile in profiles],
            snapshot_id=snapshot.snapshot_id,
            content_hash=_sha256(
                json.dumps(
                    {
                        "version": version,
                        "rules": [rule.rule_id for rule in rules],
                        "profiles": [profile.profile_id for profile in profiles],
                        "snapshot": snapshot.snapshot_id,
                    },
                    ensure_ascii=False,
                    sort_keys=True,
                )
            ),
            created_at=_now(),
        )
        self.repository.create_release(release)
        self.evidence.register_release(release=release, snapshot=snapshot)
        for rule in rules:
            self.repository.add_diagnostic(
                level="INFO",
                code="rule-released",
                message=f"rule {rule.rule_id} v{rule.rule_version} released in {version}",
                target_type="STANDARD_RULE",
                target_id=rule.rule_id,
            )
        return release.to_dict()

    def snapshot(self, release_version: str) -> dict[str, Any]:
        release = self.repository.get_release(release_version)
        if release is None:
            raise ReleaseBlockedError(f"unknown release {release_version}")
        snapshot = self.repository.get_snapshot(release.snapshot_id)
        if snapshot is None:
            raise ReleaseBlockedError(f"release {release_version} has no snapshot")
        return snapshot.to_dict()

    def diff(
        self, from_version: str, to_version: str
    ) -> dict[str, Any]:
        from_release = self.repository.get_release(from_version)
        to_release = self.repository.get_release(to_version)
        if from_release is None or to_release is None:
            raise ReleaseBlockedError("both releases must exist")
        from_rules = self._rule_map(from_release.snapshot_id)
        to_rules = self._rule_map(to_release.snapshot_id)
        changes: list[dict[str, Any]] = []
        for rule_id in sorted(set(from_rules) | set(to_rules)):
            before = from_rules.get(rule_id)
            after = to_rules.get(rule_id)
            change_kind = classify_change(before, after)
            changes.append(
                {
                    "rule_id": rule_id,
                    "change_kind": change_kind.value,
                    "from_version": before.get("rule_version") if before else None,
                    "to_version": after.get("rule_version") if after else None,
                    "breaking": change_kind
                    in (
                        ChangeKind.REMOVED,
                        ChangeKind.MODIFIED_BREAKING,
                        ChangeKind.LEVEL_CHANGED,
                    ),
                }
            )
        return {
            "from": from_version,
            "to": to_version,
            "semver": semver_impact(from_version, to_version),
            "changes": changes,
        }

    def _rule_map(self, snapshot_id: str) -> dict[str, dict[str, Any]]:
        snapshot = self.repository.get_snapshot(snapshot_id)
        if snapshot is None:
            return {}
        return {rule.get("rule_id", ""): rule for rule in snapshot.rules}

    def _dependency_cycle(self) -> list[str]:
        adjacency: dict[str, list[str]] = {}
        for rule in self.repository.list_rules():
            adjacency.setdefault(rule.rule_id, [])
            for dependency in self.repository.list_rule_dependencies(rule.rule_id):
                if dependency.get("relation") in ("REQUIRES", "MUTUALLY_REQUIRES"):
                    adjacency.setdefault(rule.rule_id, []).append(
                        dependency.get("depends_on", "")
                    )
        visiting: set[str] = set()
        visited: set[str] = set()
        stack: list[str] = []

        def visit(node: str) -> list[str] | None:
            if node in visiting:
                cycle = stack[stack.index(node) :] + [node]
                return cycle
            if node in visited:
                return None
            visiting.add(node)
            stack.append(node)
            for neighbor in adjacency.get(node, []):
                cycle = visit(neighbor)
                if cycle:
                    return cycle
            stack.pop()
            visiting.remove(node)
            visited.add(node)
            return None

        for node in adjacency:
            cycle = visit(node)
            if cycle:
                return cycle
        return []
