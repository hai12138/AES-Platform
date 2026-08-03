"""Local web security: sessions, CSRF, CSP and header hardening (S13 §8)."""

from __future__ import annotations

import hashlib
import hmac
import secrets
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any


class SessionStore:
    def __init__(self, *, ttl_hours: int = 12) -> None:
        self._sessions: dict[str, dict[str, Any]] = {}
        self._ttl = timedelta(hours=ttl_hours)

    def create(self) -> str:
        token = secrets.token_urlsafe(32)
        self._sessions[token] = {
            "created_at": datetime.now(timezone.utc),
            "csrf_token": secrets.token_urlsafe(32),
        }
        return token

    def get(self, token: str) -> dict[str, Any] | None:
        session = self._sessions.get(token)
        if session is None:
            return None
        if datetime.now(timezone.utc) - session["created_at"] > self._ttl:
            self._sessions.pop(token, None)
            return None
        return session

    def rotate(self, token: str) -> str:
        session = self.get(token)
        if session is None:
            raise KeyError("invalid session")
        self._sessions.pop(token, None)
        new_token = self.create()
        self._sessions[new_token] = session
        return new_token

    def revoke(self, token: str) -> None:
        self._sessions.pop(token, None)

    def csrf_valid(self, token: str, provided: str) -> bool:
        session = self.get(token)
        if session is None:
            return False
        expected = session["csrf_token"]
        return hmac.compare_digest(expected, provided)


class WebSecurityHeaders:
    @staticmethod
    def headers() -> dict[str, str]:
        return {
            "Content-Security-Policy": (
                "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
                "img-src 'self' data:; font-src 'self'; connect-src 'self'; "
                "frame-ancestors 'none'; base-uri 'self'; form-action 'self'"
            ),
            "X-Content-Type-Options": "nosniff",
            "X-Frame-Options": "DENY",
            "Referrer-Policy": "no-referrer",
            "Cache-Control": "no-store",
        }


def sha256_hex(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()
