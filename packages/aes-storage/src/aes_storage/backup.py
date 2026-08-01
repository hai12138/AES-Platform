"""SQLite backup, verification and restore."""

from __future__ import annotations

import hashlib
import json
import sqlite3
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

from aes_core.errors import BackupError, ErrorCode
from aes_core.fs.atomic import atomic_write_bytes


@dataclass(frozen=True)
class BackupRecord:
    backup_id: str
    path: Path
    created_at: str
    sha256: str
    size: int
    label: str = "manual"
    extra: dict = field(default_factory=dict)

    def manifest(self) -> dict:
        return {
            "backup_id": self.backup_id,
            "path": str(self.path),
            "created_at": self.created_at,
            "sha256": self.sha256,
            "size": self.size,
            "label": self.label,
            **self.extra,
        }


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _utcnow() -> str:
    return datetime.now(timezone.utc).isoformat()


class BackupManager:
    """Create, verify, list and restore SQLite backups with integrity checks."""

    def __init__(self, backup_root: str | Path) -> None:
        self.backup_root = Path(backup_root)
        self.backup_root.mkdir(parents=True, exist_ok=True)

    def create_backup(self, db_path: str | Path, *, label: str = "manual") -> BackupRecord:
        source = Path(db_path)
        if not source.exists():
            raise BackupError(ErrorCode.BACKUP_FAILED, f"database {source} does not exist")
        backup_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%f")
        temp_target = self.backup_root / f"{backup_id}.sqlite3.tmp"
        final_target = self.backup_root / f"{backup_id}.sqlite3"
        try:
            src = sqlite3.connect(str(source))
            dst = sqlite3.connect(str(temp_target))
            try:
                src.backup(dst)
            finally:
                dst.close()
                src.close()
            temp_target.replace(final_target)
        except Exception as exc:
            temp_target.unlink(missing_ok=True)
            raise BackupError(
                ErrorCode.BACKUP_FAILED,
                f"backup of {source} failed: {exc}",
                cause=exc,
            ) from exc
        record = BackupRecord(
            backup_id=backup_id,
            path=final_target,
            created_at=_utcnow(),
            sha256=_sha256(final_target),
            size=final_target.stat().st_size,
            label=label,
        )
        atomic_write_bytes(
            self.backup_root / f"{backup_id}.json",
            json.dumps(record.manifest(), ensure_ascii=False, indent=2).encode("utf-8"),
        )
        return record

    def verify(self, record: BackupRecord) -> bool:
        if not record.path.exists():
            return False
        if _sha256(record.path) != record.sha256:
            return False
        try:
            connection = sqlite3.connect(str(record.path))
            try:
                row = connection.execute("PRAGMA integrity_check").fetchone()
                return bool(row and row[0] == "ok")
            finally:
                connection.close()
        except sqlite3.DatabaseError:
            return False

    def restore(self, record: BackupRecord, *, target_db_path: str | Path) -> None:
        """Restore a backup over the target database, keeping a pre-restore copy."""
        if not self.verify(record):
            raise BackupError(
                ErrorCode.BACKUP_VERIFY_FAILED,
                f"backup {record.backup_id} failed verification; refusing to restore",
            )
        target = Path(target_db_path)
        target.parent.mkdir(parents=True, exist_ok=True)
        pre_restore = target.with_name(f"{target.name}.pre-restore-{record.backup_id}")
        try:
            if target.exists():
                pre_restore.write_bytes(target.read_bytes())
            atomic_write_bytes(target, record.path.read_bytes())
            connection = sqlite3.connect(str(target))
            try:
                row = connection.execute("PRAGMA integrity_check").fetchone()
                if not row or row[0] != "ok":
                    raise BackupError(
                        ErrorCode.RESTORE_FAILED,
                        f"restored database {target} failed integrity check",
                    )
            finally:
                connection.close()
        except Exception as exc:
            if pre_restore.exists():
                atomic_write_bytes(target, pre_restore.read_bytes())
            raise BackupError(
                ErrorCode.RESTORE_FAILED,
                f"restore of {target} failed: {exc}",
                cause=exc,
            ) from exc

    def list_records(self) -> list[BackupRecord]:
        records: list[BackupRecord] = []
        for manifest_file in sorted(self.backup_root.glob("*.json")):
            try:
                data = json.loads(manifest_file.read_text(encoding="utf-8"))
                records.append(
                    BackupRecord(
                        backup_id=data["backup_id"],
                        path=Path(data["path"]),
                        created_at=data["created_at"],
                        sha256=data["sha256"],
                        size=data["size"],
                        label=data.get("label", "manual"),
                    )
                )
            except (KeyError, json.JSONDecodeError):
                continue
        return records
