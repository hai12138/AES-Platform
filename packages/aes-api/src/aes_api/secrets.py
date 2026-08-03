"""Secret Store: references only; no plaintext persistence (S13 §15)."""

from __future__ import annotations

import os
import re
import uuid
from dataclasses import dataclass
from typing import Any


def _new_ref(prefix: str) -> str:
    return f"{prefix}-" + uuid.uuid4().hex[:12].upper()


@dataclass(frozen=True)
class SecretReference:
    ref: str
    backend: str  # env | session | keychain | file-encrypted
    key: str
    created_at: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {"ref": self.ref, "backend": self.backend, "key": self.key, "created_at": self.created_at}


class SecretStore:
    """Stores only references; resolves values on demand."""

    def __init__(self, *, session_secrets: dict[str, str] | None = None) -> None:
        self._session_secrets = dict(session_secrets or {})
        self._references: dict[str, SecretReference] = {}

    def create_reference(self, *, key: str, backend: str = "env") -> SecretReference:
        ref = SecretReference(ref=_new_ref("SEC"), backend=backend, key=key)
        self._references[ref.ref] = ref
        return ref

    def resolve(self, reference: SecretReference) -> str:
        if reference.backend == "env":
            value = os.environ.get(reference.key)
            if value is None:
                raise KeyError(f"environment variable {reference.key!r} is not set")
            return value
        if reference.backend == "session":
            value = self._session_secrets.get(reference.key)
            if value is None:
                raise KeyError(f"session secret {reference.key!r} is not available")
            return value
        if reference.backend == "keychain":
            # Keychain integration is out of scope for local fixture testing;
            # degrade explicitly instead of inventing a weak crypto scheme.
            raise KeyError("keychain backend unavailable in this build (explicit degradation)")
        raise KeyError(f"unsupported secret backend {reference.backend!r}")

    def rotate(self, reference: SecretReference, *, value: str) -> SecretReference:
        if reference.backend == "session":
            self._session_secrets[reference.key] = value
        elif reference.backend == "env":
            os.environ[reference.key] = value
        return reference

    def delete(self, reference: SecretReference) -> None:
        self._references.pop(reference.ref, None)
        if reference.backend == "session":
            self._session_secrets.pop(reference.key, None)

    def references(self) -> list[dict[str, Any]]:
        return [ref.to_dict() for ref in self._references.values()]


class SecretRedactor:
    _PATTERNS = (
        re.compile(r"(?i)(password|passwd|secret|token|api[_-]?key|authorization|bearer)\s*[:=]\s*\S+"),
        re.compile(r"(?i)sk-[A-Za-z0-9_-]{16,}"),
        re.compile(r"(?i)gh[pousr]_[A-Za-z0-9]{20,}"),
    )

    def redact(self, value: Any) -> Any:
        if isinstance(value, str):
            return self._redact_string(value)
        if isinstance(value, dict):
            return {str(k): self.redact(v) for k, v in value.items()}
        if isinstance(value, list):
            return [self.redact(v) for v in value]
        return value

    def _redact_string(self, text: str) -> str:
        result = text
        for pattern in self._PATTERNS:
            def _repl(match: re.Match[str]) -> str:
                matched = match.group(0)
                for sep in ("=", ":"):
                    if sep in matched:
                        key, _ = matched.split(sep, 1)
                        return f"{key}{sep} [REDACTED]"
                return "[REDACTED]"

            result = pattern.sub(_repl, result)
        return result
