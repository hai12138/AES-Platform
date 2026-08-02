"""Evidence collection: bounded excerpts, redaction, hashes."""

from __future__ import annotations

import hashlib
from typing import Any

from aes_validator.model.enums import EvidenceType
from aes_validator.model.types import Evidence
from aes_validator.util import redact, stable_hash


class EvidenceCollector:
    """Collects bounded, redactable, verifiable static evidence."""

    collector = "aes-validator"
    collector_version = "0.1.0"

    def file_exists(
        self,
        *,
        file: str,
        exists: bool,
        project_id: str,
    ) -> Evidence:
        evidence_type = EvidenceType.FILE_EXISTS if exists else EvidenceType.FILE_MISSING
        return self._build(
            evidence_type,
            file=file,
            location=None,
            excerpt="",
            normalized_value="exists" if exists else "missing",
            project_id=project_id,
        )

    def text_match(
        self,
        *,
        file: str,
        text: str,
        pattern: str,
        line: int,
        project_id: str,
        limit: int = 200,
    ) -> Evidence:
        excerpt = text.strip()[:limit]
        return self._build(
            EvidenceType.TEXT_MATCH,
            file=file,
            location={"line": line},
            excerpt=redact(excerpt),
            normalized_value=pattern,
            project_id=project_id,
            fingerprint=excerpt,
        )

    def config_value(
        self,
        *,
        file: str,
        key: str,
        value: str,
        project_id: str,
    ) -> Evidence:
        return self._build(
            EvidenceType.CONFIG_VALUE,
            file=file,
            location=None,
            excerpt=redact(value[:200]),
            normalized_value=f"{key}={value}",
            project_id=project_id,
        )

    def composite(
        self,
        *,
        file: str,
        description: str,
        project_id: str,
        parts: list[Evidence],
    ) -> Evidence:
        return self._build(
            EvidenceType.COMPOSITE,
            file=file,
            location=None,
            excerpt=description[:300],
            normalized_value="|".join(part.evidence_id for part in parts),
            project_id=project_id,
        )

    def _build(
        self,
        evidence_type: EvidenceType,
        *,
        file: str,
        location: dict[str, Any] | None,
        excerpt: str,
        normalized_value: str,
        project_id: str,
        fingerprint: str | None = None,
    ) -> Evidence:
        content_hash = stable_hash(
            project_id,
            file,
            normalized_value,
            str(location),
            fingerprint or excerpt,
            length=64,
        )
        evidence_id = stable_hash(
            self.collector,
            evidence_type.value,
            file,
            normalized_value,
            length=16,
        )
        return Evidence(
            evidence_id=evidence_id,
            evidence_type=evidence_type,
            file=file,
            location=location,
            excerpt=excerpt,
            normalized_value=normalized_value,
            collector=self.collector,
            collector_version=self.collector_version,
            content_hash=content_hash,
        )
