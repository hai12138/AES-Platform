"""Shared app context to avoid circular imports."""

from __future__ import annotations

from typing import Any

from aes_api.security import SessionStore


class AppContext:
    def __init__(self, services: Any, session_store: SessionStore) -> None:
        self.services = services
        self.session_store = session_store
        self.bootstrap_attempts: dict[str, list[float]] = {}
