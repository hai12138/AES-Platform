"""Transactional installation, backup and uninstall (S11 §27, §34)."""

from __future__ import annotations

import hashlib
import json
import shutil
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from aes_adapters.config import (
    atomic_write_text,
    parseable,
    remove_managed_block,
    resolve_safe,
    serialize_config,
    upsert_managed_block,
)
from aes_adapters.model import IntegrationPlan


def _utcnow() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _new_id(prefix: str) -> str:
    return f"{prefix}-" + uuid.uuid4().hex[:12].upper()


def _file_hash(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _text_hash(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


class BackupManager:
    """Copies affected files before mutation; supports restore."""

    def __init__(self, backup_root: Path) -> None:
        self.backup_root = backup_root
        self.backup_root.mkdir(parents=True, exist_ok=True)
        self.backup_id = _new_id("BCK")
        self._dir = self.backup_root / self.backup_id
        self._dir.mkdir(parents=True, exist_ok=True)
        self._manifest: list[dict[str, Any]] = []

    def backup(self, path: Path) -> str | None:
        if not path.exists():
            return None
        rel = str(path.resolve()).replace(":", "").replace("\\", "_")
        target = self._dir / f"{rel}.bak"
        shutil.copy2(path, target)
        self._manifest.append(
            {
                "original": str(path),
                "backup": str(target),
                "sha256": _file_hash(target),
            }
        )
        return str(target)

    def manifest(self) -> dict[str, Any]:
        manifest_path = self._dir / "manifest.json"
        manifest_path.write_text(
            json.dumps(self._manifest, indent=2), encoding="utf-8"
        )
        return {
            "backup_id": self.backup_id,
            "dir": str(self._dir),
            "entries": self._manifest,
        }

    def restore_all(self) -> list[str]:
        restored: list[str] = []
        for entry in self._manifest:
            target = Path(entry["original"])
            if target.exists():
                target.unlink()
            shutil.copy2(Path(entry["backup"]), target)
            restored.append(str(target))
        return restored


class TransactionalInstaller:
    """Multi-file transactional installer with stage validation and rollback."""

    def __init__(self, *, backup_root: str | Path) -> None:
        self.backup_root = Path(backup_root)

    def install(
        self,
        plan: IntegrationPlan,
        *,
        approved: bool,
        dry_run: bool = False,
        fixture_root: Path | None = None,
    ) -> dict[str, Any]:
        if not approved:
            return {"installed": False, "status": "BLOCKED", "message": "approval required"}
        staged = self._stage(plan, fixture_root=fixture_root)
        if dry_run:
            return {
                "installed": False,
                "dry_run": True,
                "files": [item["path"] for item in staged],
                "message": "dry run: no files written",
            }
        backups = BackupManager(self.backup_root)
        for item in staged:
            path = Path(item["path"])
            if path.exists():
                backups.backup(path)
        written: list[str] = []
        try:
            for item in staged:
                path = Path(item["path"])
                if item["kind"] == "modify":
                    current = path.read_text(encoding="utf-8") if path.exists() else ""
                    content = upsert_managed_block(
                        current, item["block_id"], item["content"]
                    )
                    path.parent.mkdir(parents=True, exist_ok=True)
                    atomic_write_text(path, content)
                elif item["kind"] == "structured":
                    data = {}
                    if path.exists() and path.read_text(encoding="utf-8").strip():
                        try:
                            import json as _json

                            data = _json.loads(path.read_text(encoding="utf-8"))
                        except ValueError as exc:
                            raise ValueError(f"{path} is not valid JSON: {exc}") from exc
                    cursor = data
                    for key in item["merge_key"][:-1]:
                        cursor = cursor.setdefault(key, {})
                    cursor[item["merge_key"][-1]] = item["structured_value"]
                    path.parent.mkdir(parents=True, exist_ok=True)
                    atomic_write_text(path, serialize_config(path, data))
                else:
                    path.parent.mkdir(parents=True, exist_ok=True)
                    atomic_write_text(path, item["content"])
                written.append(str(path))
        except Exception as exc:
            restored = backups.restore_all()
            for path in written:
                p = Path(path)
                if p.exists() and p not in [Path(e["original"]) for e in backups._manifest]:
                    p.unlink(missing_ok=True)
            return {
                "installed": False,
                "status": "ROLLED_BACK",
                "message": f"install failed and was rolled back: {exc}",
                "restored": restored,
                "backup": backups.manifest(),
            }
        backup_manifest = backups.manifest()
        return {
            "installed": True,
            "status": "INSTALLED",
            "files": written,
            "backup_id": backup_manifest["backup_id"],
            "backup_dir": backup_manifest["dir"],
            "backup_entries": backup_manifest["entries"],
            "file_hashes": {
                str(Path(item["path"])): _text_hash(item["content"]) for item in staged
            },
        }

    def _stage(
        self, plan: IntegrationPlan, *, fixture_root: Path | None
    ) -> list[dict[str, Any]]:
        staged: list[dict[str, Any]] = []
        for entry in plan.files_to_create:
            staged.append(
                {
                    "path": entry["path"],
                    "content": entry["content"],
                    "kind": "create",
                    "block_id": "",
                }
            )
        for entry in plan.files_to_modify:
            kind = entry.get("kind", "modify")
            if kind == "structured":
                structured_value = None
                try:
                    import json as _json

                    parsed = _json.loads(entry["content"])
                    structured_value = parsed
                    # The plan carries the full document; the merge key
                    # addresses the leaf value that must be written.
                    for key in entry.get("merge_key", []):
                        if isinstance(structured_value, dict):
                            structured_value = structured_value.get(key, {})
                except ValueError:
                    structured_value = {"command": "aes", "args": ["mcp", "serve", "--transport", "stdio"]}
                staged.append(
                    {
                        "path": entry["path"],
                        "content": entry["content"],
                        "kind": "structured",
                        "block_id": "",
                        "merge_key": entry["merge_key"],
                        "structured_value": structured_value,
                    }
                )
                continue
            staged.append(
                {
                    "path": entry["path"],
                    "content": entry["content"],
                    "kind": "modify",
                    "block_id": entry["managed_block_id"],
                }
            )
        # Validate staged content before any write.
        for item in staged:
            path = Path(item["path"])
            if path.suffix.lower() in (".json", ".yaml", ".yml", ".toml") and path.exists():
                if not parseable(path):
                    raise ValueError(f"existing config is not parseable: {path}")
        return staged


class Uninstaller:
    """Remove only AES-managed content; preserve user files."""

    def __init__(self, *, backup_root: str | Path) -> None:
        self.backup_root = Path(backup_root)

    def uninstall(
        self,
        plan: IntegrationPlan,
        *,
        installed_files: list[str],
        managed_blocks: list[dict[str, Any]],
        approved: bool,
        dry_run: bool = False,
    ) -> dict[str, Any]:
        if not approved:
            return {"uninstalled": False, "status": "BLOCKED", "message": "approval required"}
        removals: list[str] = []
        block_removals: list[str] = []
        for rel in installed_files:
            path = Path(rel)
            if path.exists() and path.is_file():
                removals.append(str(path))
        for block in managed_blocks:
            path = Path(block["path"])
            if path.exists():
                text = path.read_text(encoding="utf-8")
                updated = remove_managed_block(text, block["block_id"])
                if updated != text:
                    backups = BackupManager(self.backup_root)
                    backups.backup(path)
                    if not dry_run:
                        if updated.strip() == "":
                            # The file contained only the AES managed block:
                            # remove it instead of leaving an empty file.
                            path.unlink(missing_ok=True)
                        else:
                            atomic_write_text(path, updated)
                    block_removals.append(str(path))
        if dry_run:
            return {
                "uninstalled": False,
                "dry_run": True,
                "files_to_remove": removals,
                "blocks_to_remove": block_removals,
            }
        removed: list[str] = []
        for path in removals:
            p = Path(path)
            if p.exists():
                p.unlink()
                removed.append(str(p))
                try:
                    parent = p.parent
                    while parent != parent.parent and not list(parent.iterdir()):
                        parent.rmdir()
                        parent = parent.parent
                except OSError:
                    pass
        return {
            "uninstalled": True,
            "removed_files": removed,
            "removed_blocks": block_removals,
            "message": "user files preserved; only AES managed content removed",
        }
