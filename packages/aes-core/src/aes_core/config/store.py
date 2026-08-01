"""User config persistence with atomic writes and no silent overwrite."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

from aes_core.config.model import default_aes_home
from aes_core.errors import ConfigError, ErrorCode
from aes_core.fs.atomic import FileTransaction


class UserConfigStore:
    """Load/save the user-level configuration file.

    Guarantees:
    * writes go through FileTransaction (atomic replace, rollback on failure);
    * the previous file is preserved as `<file>.bak` before any overwrite;
    * persistence only happens through explicit `set(..., persist=True)` or `save()`.
    """

    def __init__(self, path: Path | None = None) -> None:
        self.path = path or (default_aes_home() / "config.yaml")
        self._data: dict[str, Any] = self._load()

    def _load(self) -> dict[str, Any]:
        if not self.path.exists():
            return {}
        try:
            data = yaml.safe_load(self.path.read_text(encoding="utf-8"))
        except Exception as exc:
            raise ConfigError(
                ErrorCode.CFG_PARSE,
                f"failed to parse user config {self.path}: {exc}",
                cause=exc,
            ) from exc
        return data if isinstance(data, dict) else {}

    def get(self, key: str, default: Any = None) -> Any:
        cursor: Any = self._data
        for part in key.split("."):
            if not isinstance(cursor, dict) or part not in cursor:
                return default
            cursor = cursor[part]
        return cursor

    def set(self, key: str, value: Any, *, persist: bool = False) -> None:
        """Explicitly set a key; only writes to disk when persist=True."""
        parts = key.split(".")
        cursor = self._data
        for part in parts[:-1]:
            nested = cursor.get(part)
            if not isinstance(nested, dict):
                nested = {}
                cursor[part] = nested
            cursor = nested
        cursor[parts[-1]] = value
        if persist:
            self.save()

    def as_dict(self) -> dict[str, Any]:
        return dict(self._data)

    def save(self) -> None:
        """Persist current in-memory data atomically with a backup of the previous file."""
        self.path.parent.mkdir(parents=True, exist_ok=True)
        payload = yaml.safe_dump(self._data, sort_keys=False, allow_unicode=True)
        transaction = FileTransaction()
        try:
            if self.path.exists():
                backup = self.path.with_suffix(self.path.suffix + ".bak")
                transaction.stage_bytes(backup, self.path.read_bytes())
            transaction.stage_bytes(self.path, payload.encode("utf-8"))
            transaction.commit_all()
        except Exception as exc:
            transaction.rollback()
            raise ConfigError(
                ErrorCode.CFG_WRITE_DENIED,
                f"failed to save user config {self.path}: {exc}",
                cause=exc,
            ) from exc
