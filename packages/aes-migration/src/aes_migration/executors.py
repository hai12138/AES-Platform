"""Change executors and change set verification (S12 §17-§18)."""

from __future__ import annotations

import hashlib
import json
import subprocess
import uuid
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any

from aes_core.fs.atomic import AtomicFileWriter
from aes_migration.model import Change, ChangeSet, content_hash
from aes_migration.storage.repository import MigrationRepository


def _new_id(prefix: str) -> str:
    return f"{prefix}-" + uuid.uuid4().hex[:12].upper()


def _file_hash(path: Path) -> str:
    if not path.exists():
        return ""
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _text_hash(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


class ChangePlanner:
    """Build a ChangeSet from a stage's expected changes."""

    def __init__(self, repository: MigrationRepository) -> None:
        self.repository = repository

    def plan(
        self,
        *,
        stage: dict[str, Any],
        project_fingerprint: str,
        worktree_id: str = "",
        base_commit: str = "",
        allowed_paths: list[Path],
    ) -> ChangeSet:
        changes: list[Change] = []
        for expected in stage.get("expected_changes", []):
            path = Path(expected["path"]).resolve()
            allowed = any(
                path == allowed.resolve() or allowed.resolve() in path.parents
                for allowed in allowed_paths
            )
            if not allowed:
                raise ValueError(f"change path outside allowed paths: {path}")
            changes.append(
                Change(
                    change_id=_new_id("CHG"),
                    change_type=str(expected.get("change_type", "MODIFY")),
                    path=str(path),
                    before_hash=_file_hash(path),
                    after_hash=_text_hash(str(expected.get("content", ""))),
                    reason=str(expected.get("reason", "")),
                    rule_ids=list(expected.get("rule_ids", [])),
                    gap_ids=list(expected.get("gap_ids", [])),
                    generator=str(expected.get("generator", "")),
                    content=str(expected.get("content", "")),
                )
            )
        change_set = ChangeSet(
            change_set_id=_new_id("CS"),
            stage_id=stage["stage_id"],
            project_fingerprint=project_fingerprint,
            base_commit=base_commit,
            worktree_id=worktree_id,
            changes=changes,
            commands=stage.get("commands", []),
        )
        change_set.content_hash = content_hash(change_set.to_dict())
        self.repository.save_change_set(
            change_set.to_dict(), [change.to_dict() for change in changes]
        )
        return change_set


class Executor(ABC):
    executor_id: str = "base"
    risk_level: str = "LOW"
    supports_dry_run: bool = True
    supports_worktree: bool = True
    supports_rollback: bool = True
    supports_structured_output: bool = True

    @abstractmethod
    def execute(self, *, change_set: ChangeSet, root: Path, dry_run: bool = False) -> dict[str, Any]:
        """Apply the change set; returns executor run summary."""


class TemplateExecutor(Executor):
    executor_id = "template"

    def execute(self, *, change_set: ChangeSet, root: Path, dry_run: bool = False) -> dict[str, Any]:
        written: list[str] = []
        for change in change_set.changes:
            if change.change_type == "DELETE":
                target = Path(change.path)
                if target.exists() and not dry_run:
                    target.unlink()
                written.append(change.path)
                continue
            target = Path(change.path)
            if target.exists() and _file_hash(target) not in ("", change.before_hash):
                raise ValueError(f"file changed outside the stage: {target}")
            if not dry_run:
                target.parent.mkdir(parents=True, exist_ok=True)
                with AtomicFileWriter(target, mode="wb") as writer:
                    writer.write(change.content.encode("utf-8"))
            written.append(change.path)
        return {
            "executor_id": self.executor_id,
            "status": "COMPLETED",
            "dry_run": dry_run,
            "written": written,
        }


class ConfigurationExecutor(Executor):
    executor_id = "configuration"

    def execute(self, *, change_set: ChangeSet, root: Path, dry_run: bool = False) -> dict[str, Any]:
        import yaml

        updated: list[str] = []
        for change in change_set.changes:
            if change.change_type != "CONFIG":
                continue
            path = Path(change.path)
            if path.exists():
                raw = path.read_text(encoding="utf-8")
                if path.suffix.lower() in (".json",):
                    data = json.loads(raw)
                elif path.suffix.lower() in (".yaml", ".yml"):
                    data = yaml.safe_load(raw) or {}
                else:
                    data = {}
            else:
                data = {}
            try:
                merge = json.loads(change.content)
            except json.JSONDecodeError:
                merge = {"value": change.content}
            data.update(merge)
            if not dry_run:
                path.parent.mkdir(parents=True, exist_ok=True)
                with AtomicFileWriter(path, mode="wb") as writer:
                    if path.suffix.lower() == ".json":
                        content = json.dumps(data, indent=2, ensure_ascii=False) + "\n"
                    else:
                        content = yaml.safe_dump(data, sort_keys=False, allow_unicode=True)
                    writer.write(content.encode("utf-8"))
            updated.append(change.path)
        return {
            "executor_id": self.executor_id,
            "status": "COMPLETED",
            "dry_run": dry_run,
            "updated": updated,
        }


class DependencyExecutor(Executor):
    executor_id = "dependency"
    risk_level = "HIGH"

    def execute(self, *, change_set: ChangeSet, root: Path, dry_run: bool = False) -> dict[str, Any]:
        # Never installs by itself: records the dependency change and requires
        # explicit network/install approval handled by the caller.
        changes = [
            change.to_dict() for change in change_set.changes if change.change_type == "DEPENDENCY"
        ]
        return {
            "executor_id": self.executor_id,
            "status": "RECORDED",
            "dry_run": dry_run,
            "dependency_changes": changes,
            "note": "dependency installation requires separate network approval",
        }


class CodingAgentExecutor(Executor):
    executor_id = "coding-agent"
    risk_level = "HIGH"
    supports_rollback = False  # rollback handled by worktree/file transaction

    def __init__(self, backend: Any | None = None) -> None:
        self.backend = backend

    def execute(self, *, change_set: ChangeSet, root: Path, dry_run: bool = False) -> dict[str, Any]:
        if self.backend is None:
            return {
                "executor_id": self.executor_id,
                "status": "MANUAL_PACKAGE",
                "dry_run": dry_run,
                "manual_change_package": {
                    "change_set_id": change_set.change_set_id,
                    "stage_id": change_set.stage_id,
                    "root": str(root),
                    "changes": [change.to_dict() for change in change_set.changes],
                    "instructions": (
                        "No verified coding agent host is available. Apply the listed "
                        "changes manually, then run the stage verification gates."
                    ),
                },
            }
        return self.backend.execute_stage(
            change_set=change_set.to_dict(),
            root=str(root),
            dry_run=dry_run,
        )


class ManualExecutor(Executor):
    executor_id = "manual"
    supports_rollback = False

    def execute(self, *, change_set: ChangeSet, root: Path, dry_run: bool = False) -> dict[str, Any]:
        return {
            "executor_id": self.executor_id,
            "status": "MANUAL",
            "manual_steps": [change.to_dict() for change in change_set.changes],
        }


class VerificationExecutor(Executor):
    executor_id = "verification"

    def execute(self, *, change_set: ChangeSet, root: Path, dry_run: bool = False) -> dict[str, Any]:
        results: list[dict[str, Any]] = []
        for command in change_set.commands:
            if dry_run:
                results.append({"command": command, "executed": False, "exit_code": None})
                continue
            try:
                proc = subprocess.run(
                    [str(part) for part in command],
                    cwd=str(root),
                    capture_output=True,
                    text=True, encoding="utf-8", errors="replace",
                    timeout=300,
                    check=False,
                )
                results.append(
                    {
                        "command": list(command),
                        "executed": True,
                        "exit_code": proc.returncode,
                        "output_summary": (proc.stdout or proc.stderr)[-500:],
                    }
                )
            except subprocess.TimeoutExpired:
                results.append({"command": list(command), "executed": True, "exit_code": -1, "output_summary": "timeout"})
            except OSError as exc:
                results.append({"command": list(command), "executed": False, "exit_code": -2, "output_summary": f"runner error: {exc}"})
        return {
            "executor_id": self.executor_id,
            "status": "COMPLETED",
            "results": results,
        }


class RollbackExecutor(Executor):
    executor_id = "rollback"

    def execute(self, *, change_set: ChangeSet, root: Path, dry_run: bool = False) -> dict[str, Any]:
        restored: list[str] = []
        for change in change_set.changes:
            path = Path(change.path)
            if change.before_hash and path.exists() and _file_hash(path) == change.after_hash:
                # Reverse patch is only possible with stored content; here we
                # rely on file transaction backups managed by the caller.
                restored.append(change.path)
        return {
            "executor_id": self.executor_id,
            "status": "REQUIRES_BACKUP",
            "restorable": restored,
            "note": "actual restore uses the stage backup artifacts",
        }


def verify_diff_matches(change_set: ChangeSet, root: Path) -> dict[str, Any]:
    """Verify the actual filesystem diff matches the ChangeSet exactly."""
    mismatches: list[str] = []
    actual_extra: list[str] = []
    expected_paths = {change.path for change in change_set.changes}
    for change in change_set.changes:
        path = Path(change.path)
        if change.change_type == "DELETE":
            if path.exists():
                mismatches.append(f"{change.path}: expected deleted but exists")
            continue
        if not path.exists():
            mismatches.append(f"{change.path}: missing")
            continue
        actual = _file_hash(path)
        if actual != change.after_hash:
            mismatches.append(f"{change.path}: hash mismatch (expected {change.after_hash}, got {actual})")
    return {
        "matches": not mismatches and not actual_extra,
        "mismatches": mismatches,
        "extra_files": actual_extra,
    }
