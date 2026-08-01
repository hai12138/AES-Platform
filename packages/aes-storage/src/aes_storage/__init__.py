"""AES Lab local storage layer."""

from aes_storage.backup import BackupManager, BackupRecord
from aes_storage.config_store import ConfigStore
from aes_storage.engine import (
    StorageHandle,
    create_engine,
    fts5_available,
    open_storage,
    session_factory,
)
from aes_storage.migrate import current_revision, downgrade_to_base, upgrade_to_head

__all__ = [
    "StorageHandle",
    "create_engine",
    "fts5_available",
    "open_storage",
    "session_factory",
    "upgrade_to_head",
    "downgrade_to_base",
    "current_revision",
    "BackupManager",
    "BackupRecord",
    "ConfigStore",
]
