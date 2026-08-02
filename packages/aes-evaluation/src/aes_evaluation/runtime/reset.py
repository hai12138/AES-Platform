"""Environment reset strategies (never touch files outside the project)."""

from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Any

from aes_evaluation.errors import environment_blocked
from aes_evaluation.model.enums import ResetStrategy
from aes_evaluation.util import project_fingerprint, stable_hash


class EnvironmentResetter:
    def __init__(self, project_root: Path, *, temp_root: Path) -> None:
        self.project_root = Path(project_root)
        self.temp_root = Path(temp_root)

    def snapshot_state(self, rel_paths: list[str]) -> dict[str, Any]:
        state: dict[str, str] = {}
        for rel in rel_paths:
            path = self.project_root / rel
            if path.is_file():
                try:
                    state[rel] = path.read_text(encoding="utf-8", errors="replace")[:500]
                except OSError:
                    state[rel] = "unreadable"
        return state

    def reset(
        self,
        strategy: ResetStrategy,
        *,
        state_paths: list[str],
        custom_command: list[str] | None = None,
    ) -> dict[str, Any]:
        if strategy == ResetStrategy.NONE:
            return {"strategy": "NONE", "ok": True}
        if strategy == ResetStrategy.FIXTURE_RELOAD:
            return self._fixture_reload(state_paths)
        if strategy == ResetStrategy.FILESYSTEM_RESTORE:
            return self._fixture_reload(state_paths)
        if strategy == ResetStrategy.PROCESS_RESTART:
            return {"strategy": "PROCESS_RESTART", "ok": True}
        if strategy == ResetStrategy.CUSTOM_APPROVED:
            if not custom_command:
                raise environment_blocked("custom reset requires an approved command")
            from aes_evaluation.runtime.process import safe_run

            result = safe_run(
                custom_command,
                cwd=self.project_root,
                env=None,
                timeout_seconds=30,
            )
            return {
                "strategy": "CUSTOM_APPROVED",
                "ok": result.exit_code == 0,
                "exit_code": result.exit_code,
                "stderr": result.stderr[:500],
            }
        raise environment_blocked(f"reset strategy {strategy.value} not supported")

    def _fixture_reload(self, state_paths: list[str]) -> dict[str, Any]:
        """Restore tracked fixture files from a temp snapshot."""
        ok = True
        messages: list[str] = []
        for rel in state_paths:
            backup = self.temp_root / "fixture_snapshot" / rel
            target = self.project_root / rel
            if backup.exists():
                try:
                    target.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(backup, target)
                except OSError as exc:
                    ok = False
                    messages.append(f"{rel}: {exc}")
        return {"strategy": "FIXTURE_RELOAD", "ok": ok, "messages": messages}

    def backup_fixture(self, rel_paths: list[str]) -> None:
        for rel in rel_paths:
            source = self.project_root / rel
            if not source.is_file():
                continue
            backup = self.temp_root / "fixture_snapshot" / rel
            backup.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, backup)

    def fingerprint_after_reset(self, state_paths: list[str]) -> dict[str, str]:
        return self.snapshot_state(state_paths)
