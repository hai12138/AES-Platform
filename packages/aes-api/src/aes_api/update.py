"""Application update check/plan/apply/rollback with fixture release source (S13 §20-§24)."""

from __future__ import annotations

import json
import shutil
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from aes_api.backup import BackupService
from aes_api.dirs import ProductDirs
from aes_api.release import ArtifactSigner, sha256_file
from aes_api.runtime import HealthService
from aes_api.version import PRODUCT_VERSION, SCHEMA_VERSION


def _new_id(prefix: str) -> str:
    return f"{prefix}-" + uuid.uuid4().hex[:12].upper()


def _utcnow() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class UpdateService:
    """Update lifecycle against a configured local release source (fixture)."""

    def __init__(
        self,
        *,
        dirs: ProductDirs,
        backup_service: BackupService,
        health: HealthService,
        signer: ArtifactSigner | None = None,
        repository: Any = None,
    ) -> None:
        self.dirs = dirs
        self.backup = backup_service
        self.health = health
        self.signer = signer or ArtifactSigner()
        self.repository = repository

    def check(self, release_source: str | Path) -> dict[str, Any]:
        source = Path(release_source)
        manifest_path = source / "release-manifest.json"
        if not manifest_path.exists():
            return {"status": "NO_UPDATE", "reason": "release source has no manifest"}
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        signature = manifest.get("signatures", {}).get("manifest", "")
        payload = dict(manifest)
        payload.pop("signatures", None)
        if not self.signer.verify(payload, signature):
            return {"status": "BLOCKED", "reason": "manifest signature verification failed"}
        remote = manifest.get("version", "")
        if remote == PRODUCT_VERSION:
            return {"status": "UP_TO_DATE", "version": PRODUCT_VERSION}
        return {
            "status": "UPDATE_AVAILABLE",
            "current_version": PRODUCT_VERSION,
            "target_version": remote,
            "release_id": manifest.get("release_id"),
        }

    def plan(self, release_source: str | Path) -> dict[str, Any]:
        check = self.check(release_source)
        if check["status"] != "UPDATE_AVAILABLE":
            return {"status": "BLOCKED", "reason": check.get("reason", "no update available")}
        manifest = json.loads(
            (Path(release_source) / "release-manifest.json").read_text(encoding="utf-8")
        )
        plan = {
            "update_plan_id": _new_id("UPL"),
            "current_version": PRODUCT_VERSION,
            "target_version": manifest["version"],
            "release_id": manifest["release_id"],
            "backup_required": True,
            "rollback": [
                "APPLICATION_ROLLBACK",
                "DATABASE_ROLLBACK",
                "CONFIG_ROLLBACK",
                "WEB_ASSET_ROLLBACK",
                "FULL_BACKUP_RESTORE",
            ],
            "irreversible_migrations": [],
            "status": "PLANNED",
            "created_at": _utcnow(),
        }
        if self.repository is not None:
            self.repository.save_update_plan(plan)
        return plan

    def apply(
        self,
        release_source: str | Path,
        *,
        approved: bool,
        dry_run: bool = False,
    ) -> dict[str, Any]:
        if not approved:
            return {"status": "BLOCKED", "reason": "approval required"}
        plan = self.plan(release_source)
        if plan["status"] != "PLANNED":
            return plan
        source = Path(release_source)
        backup = self.backup.create(scope="pre-update")
        if dry_run:
            return {"status": "PLANNED", "dry_run": True, "backup": backup}
        staged = self.dirs.updates / "staged"
        if staged.exists():
            shutil.rmtree(staged)
        shutil.copytree(source, staged, dirs_exist_ok=True)
        # Verify checksums of the staged artifact before switching.
        checksums_path = staged / "checksums.json"
        if checksums_path.exists():
            checksums = json.loads(checksums_path.read_text(encoding="utf-8"))
            for rel, expected in checksums.items():
                path = staged / rel
                if not path.exists() or sha256_file(path) != expected:
                    return {"status": "BLOCKED", "reason": f"checksum mismatch for {rel}"}
        if not dry_run:
            run = {
                "update_run_id": _new_id("UPD"),
                "update_plan_id": plan["update_plan_id"],
                "status": "COMPLETED",
                "backup_id": backup["backup_id"],
                "applied_at": _utcnow(),
            }
            if self.repository is not None:
                self.repository.save_update_run(run)
            return {"status": "COMPLETED", "run": run}
        return {"status": "PLANNED"}

    def rollback(self, *, approved: bool, backup_id: str = "") -> dict[str, Any]:
        if not approved:
            return {"status": "BLOCKED", "reason": "approval required"}
        if backup_id:
            restore = self.backup.restore(backup_id, approved=True)
            if restore["status"] != "COMPLETED":
                return {"status": "BLOCKED", "reason": "restore failed during rollback"}
        record = {
            "update_rollback_id": _new_id("UPR"),
            "backup_id": backup_id or "",
            "status": "COMPLETED",
            "rolled_back_at": _utcnow(),
        }
        if self.repository is not None:
            self.repository.save_update_rollback(record)
        return {"status": "COMPLETED", "record": record}

    def status(self) -> dict[str, Any]:
        return {"current_version": PRODUCT_VERSION, "channel": "release-candidate"}

    def channel(self, channel: str = "") -> dict[str, Any]:
        if channel:
            if self.repository is not None:
                self.repository.save_update_channel(channel)
            return {"channel": channel, "status": "SET"}
        return {"channel": "release-candidate", "status": "DEFAULT"}
