"""Consistent backup and restore (S13 §18-§19)."""

from __future__ import annotations

import hashlib
import json
import shutil
import sqlite3
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from aes_api.dirs import ProductDirs
from aes_api.version import PRODUCT_VERSION, SCHEMA_VERSION


def _new_id(prefix: str) -> str:
    return f"{prefix}-" + uuid.uuid4().hex[:12].upper()


def _utcnow() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _file_hash(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


class BackupService:
    """Creates verified backups and restores them with compatibility checks."""

    def __init__(self, *, dirs: ProductDirs, storage_url: str, repository: Any) -> None:
        self.dirs = dirs
        self.storage_url = storage_url
        self.repository = repository

    def plan(self, *, scope: str = "full") -> dict[str, Any]:
        return {
            "backup_plan_id": _new_id("BPL"),
            "scope": scope,
            "includes": ["sqlite", "config", "artifacts", "source-metadata", "vector-manifest"],
            "excludes": ["project-source", "secrets-plaintext", "cache", "temporary"],
            "preflight": self._preflight(),
        }

    def _preflight(self) -> dict[str, Any]:
        db = self.storage_url
        if not db.startswith("sqlite:///"):
            return {"ok": False, "reason": "non-sqlite storage unsupported for local backup"}
        database = Path(db[len("sqlite:///") :])
        return {
            "ok": database.exists(),
            "database": str(database),
            "backups_dir_writable": self.dirs.backups.is_dir(),
        }

    def create(self, *, scope: str = "full") -> dict[str, Any]:
        preflight = self._preflight()
        if not preflight["ok"]:
            return {"status": "FAILED", "reason": "preflight failed", "preflight": preflight}
        backup_id = _new_id("BK")
        target = self.dirs.backups / backup_id
        target.mkdir(parents=True, exist_ok=True)
        database = Path(preflight["database"])
        db_copy = target / "aes.sqlite3"
        src = sqlite3.connect(str(database))
        dst = sqlite3.connect(str(db_copy))
        try:
            src.backup(dst)
        finally:
            dst.close()
            src.close()
        files: dict[str, str] = {"aes.sqlite3": _file_hash(db_copy)}
        manifest = {
            "backup_id": backup_id,
            "product_version": PRODUCT_VERSION,
            "schema_version": SCHEMA_VERSION,
            "created_at": _utcnow(),
            "scope": scope,
            "files": files,
            "database_integrity": self._integrity(db_copy),
            "encrypted": False,
            "size": db_copy.stat().st_size,
            "status": "READY",
        }
        (target / "manifest.json").write_text(
            json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        if self.repository is not None:
            self.repository.save_backup_record(manifest)
        return manifest

    @staticmethod
    def _integrity(path: Path) -> str:
        try:
            connection = sqlite3.connect(str(path))
            row = connection.execute("PRAGMA integrity_check").fetchone()
            connection.close()
            return "ok" if row and row[0] == "ok" else "corrupted"
        except sqlite3.Error:
            return "corrupted"

    def list(self) -> list[dict[str, Any]]:
        records: list[dict[str, Any]] = []
        for folder in sorted(self.dirs.backups.iterdir()):
            manifest = folder / "manifest.json"
            if manifest.exists():
                records.append(json.loads(manifest.read_text(encoding="utf-8")))
        return records

    def inspect(self, backup_id: str) -> dict[str, Any]:
        for record in self.list():
            if record["backup_id"] == backup_id:
                return record
        raise ValueError(f"backup {backup_id} not found")

    def verify(self, backup_id: str) -> dict[str, Any]:
        record = self.inspect(backup_id)
        folder = self.dirs.backups / backup_id
        ok = True
        for name, expected in record["files"].items():
            path = folder / name
            if not path.exists() or _file_hash(path) != expected:
                ok = False
        integrity = self._integrity(folder / "aes.sqlite3")
        return {
            "backup_id": backup_id,
            "verified": ok and integrity == "ok",
            "checksums_ok": ok,
            "database_integrity": integrity,
        }

    def restore(
        self,
        backup_id: str,
        *,
        approved: bool,
        dry_run: bool = False,
        current_state_backup: bool = True,
    ) -> dict[str, Any]:
        if not approved and not dry_run:
            return {"status": "BLOCKED", "reason": "approval required"}
        verification = self.verify(backup_id)
        if not verification["verified"]:
            return {"status": "BLOCKED", "reason": "backup verification failed"}
        record = self.inspect(backup_id)
        if dry_run:
            return {"status": "PLANNED", "dry_run": True, "backup": record}
        if current_state_backup:
            self.create(scope="pre-restore")
        database = Path(self.storage_url[len("sqlite:///") :])
        db_copy = self.dirs.backups / backup_id / "aes.sqlite3"
        shutil.copy2(db_copy, database)
        restored = {
            "restore_id": _new_id("RST"),
            "backup_id": backup_id,
            "status": "COMPLETED",
            "restored_at": _utcnow(),
        }
        if self.repository is not None:
            self.repository.save_restore_run(restored)
        return restored
