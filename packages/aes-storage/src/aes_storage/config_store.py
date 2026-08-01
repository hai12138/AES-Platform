"""Runtime configuration persistence on top of system_config."""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from aes_core.errors import ErrorCode, StorageError
from aes_storage.models.system_config import SystemConfig


def _utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


class ConfigStore:
    """Explicit read/write access to persisted runtime configuration.

    Writes are always explicit (`set`/`delete`); nothing is overwritten
    implicitly, satisfying the no-silent-overwrite contract.
    """

    def __init__(self, session_factory: sessionmaker[Session]) -> None:
        self._session_factory = session_factory

    def get(self, key: str) -> str | None:
        with self._session_factory() as session:
            row = session.get(SystemConfig, key)
            return row.value if row else None

    def get_all(self, *, scope: str | None = None) -> dict[str, str]:
        with self._session_factory() as session:
            statement = select(SystemConfig)
            if scope is not None:
                statement = statement.where(SystemConfig.scope == scope)
            return {row.key: row.value for row in session.scalars(statement)}

    def set(self, key: str, value: str, *, scope: str = "user") -> None:
        try:
            with self._session_factory() as session:
                row = session.get(SystemConfig, key)
                if row is None:
                    session.add(SystemConfig(key=key, value=value, scope=scope, updated_at=_utcnow()))
                else:
                    row.value = value
                    row.scope = scope
                    row.updated_at = _utcnow()
                session.commit()
        except Exception as exc:
            raise StorageError(
                ErrorCode.STORAGE_OPERATION,
                f"failed to write config key {key!r}: {exc}",
                details={"key": key},
                cause=exc,
            ) from exc

    def delete(self, key: str) -> bool:
        with self._session_factory() as session:
            row = session.get(SystemConfig, key)
            if row is None:
                return False
            session.delete(row)
            session.commit()
            return True
