"""Project lock (.aes/aes.lock) management (S12 §29)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

from aes_core.fs.atomic import AtomicFileWriter
from aes_migration.model import content_hash
from aes_migration.storage.repository import MigrationRepository


class ProjectLockService:
    def __init__(self, repository: MigrationRepository) -> None:
        self.repository = repository

    def build(
        self,
        *,
        project_id: str,
        blueprint: dict[str, Any] | None = None,
        migration_plan: dict[str, Any] | None = None,
        acceptance: dict[str, Any] | None = None,
        version: str = "1.0.0",
    ) -> dict[str, Any]:
        lock = {
            "project_id": project_id,
            "version": version,
            "standard": {
                "release": (blueprint or {}).get("standard_release", ""),
                "snapshot": (blueprint or {}).get("standard_snapshot", ""),
            },
            "profiles": (blueprint or {}).get("selected_profiles", []),
            "validator": "0.1.0",
            "evaluation": {"dataset": (blueprint or {}).get("evaluation_dataset", "DS-MCP-DEFAULT")},
            "workflow": "S10-RELEASE",
            "skill": "S10-RELEASE",
            "host_adapter": "S11-RELEASE",
            "mcp_server": "0.1.0",
            "blueprint": (blueprint or {}).get("blueprint_id", ""),
            "migration_plan": (migration_plan or {}).get("migration_plan_id", ""),
            "acceptance": (acceptance or {}).get("acceptance_id", ""),
        }
        lock["content_hash"] = content_hash(lock)
        self.repository.save_lock_version(lock, version=version)
        return lock

    def render(self, lock: dict[str, Any]) -> str:
        return yaml.safe_dump(lock, sort_keys=False, allow_unicode=True)

    def write(self, project_root: str | Path, lock: dict[str, Any]) -> Path:
        root = Path(project_root)
        target = root / ".aes" / "aes.lock"
        target.parent.mkdir(parents=True, exist_ok=True)
        with AtomicFileWriter(target, mode="wb") as writer:
            writer.write(self.render(lock).encode("utf-8"))
        return target

    def diff(self, old: dict[str, Any] | None, new: dict[str, Any]) -> dict[str, Any]:
        import difflib

        old_text = self.render(old) if old else ""
        new_text = self.render(new)
        return {
            "changed": bool(old is None or old_text != new_text),
            "diff": "".join(
                difflib.unified_diff(
                    old_text.splitlines(keepends=True),
                    new_text.splitlines(keepends=True),
                    fromfile="before/aes.lock",
                    tofile="after/aes.lock",
                )
            ),
        }
