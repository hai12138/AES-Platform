"""Standard migration model, diff and impact analysis (S6)."""

from __future__ import annotations

import uuid
from datetime import datetime

from aes_standards.model import ChangeKind, MigrationChange, MigrationManifest
from aes_standards.releases import ReleaseService
from aes_standards.storage.repository import StandardsRepository


def _now() -> datetime:
    return datetime.now().astimezone().replace(tzinfo=None)


class MigrationService:
    def __init__(
        self,
        repository: StandardsRepository,
        releases: ReleaseService,
    ) -> None:
        self.repository = repository
        self.releases = releases

    def plan(self, from_standard: str, to_standard: str) -> dict[str, Any]:
        diff = self.releases.diff(from_standard, to_standard)
        breaking = [
            change["rule_id"]
            for change in diff["changes"]
            if change["breaking"]
        ]
        deprecated = [
            change["rule_id"]
            for change in diff["changes"]
            if change["change_kind"] in ("DEPRECATED", "REMOVED", "REPLACED")
        ]
        replacements = [
            change["rule_id"]
            for change in diff["changes"]
            if change["change_kind"] == "REPLACED"
        ]
        manifest = MigrationManifest(
            migration_id=f"MIG-{uuid.uuid4().hex[:12]}",
            from_standard=from_standard,
            to_standard=to_standard,
            rule_changes=[
                MigrationChange(
                    rule_id=change["rule_id"],
                    change_kind=ChangeKind(change["change_kind"]),
                    from_version=change["from_version"],
                    to_version=change["to_version"],
                )
                for change in diff["changes"]
            ],
            profile_changes=[],
            parameter_changes=[],
            deprecated_rules=deprecated,
            replacement_rules=replacements,
            breaking_changes=breaking,
            project_actions=[
                f"review project lock for {rule_id}" for rule_id in breaking
            ],
            validator_requirements=[
                f"update validator capability for {rule_id}" for rule_id in breaking
            ],
            rollback="restore previous Standard Snapshot and project lock",
        )
        self.repository.create_migration(manifest)
        return manifest.to_dict()
