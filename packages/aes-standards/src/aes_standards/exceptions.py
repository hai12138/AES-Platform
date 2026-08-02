"""Rule exemption lifecycle (S6)."""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta
from typing import Any

from aes_standards.errors import GovernanceBlockedError, RuleNotFoundError
from aes_standards.evidence import StandardsEvidence, node_id_for
from aes_standards.model import (
    ExceptionRecord,
    ExceptionStatus,
    RuleLevel,
)
from aes_standards.storage.repository import StandardsRepository


def _now() -> datetime:
    return datetime.now().astimezone().replace(tzinfo=None)


class ExceptionService:
    def __init__(
        self,
        repository: StandardsRepository,
        evidence: StandardsEvidence,
    ) -> None:
        self.repository = repository
        self.evidence = evidence

    def request(
        self,
        rule_id: str,
        *,
        scope: str,
        reason: str,
        expires_at: datetime | None = None,
        risk_acceptance: str = "",
        evidence: str = "",
        project_id: str | None = None,
        profile_id: str | None = None,
        compensating_controls: list[str] | None = None,
    ) -> dict[str, Any]:
        rule = self.repository.get_rule(rule_id)
        if rule is None:
            raise RuleNotFoundError(rule_id)
        if expires_at is None:
            expires_at = _now() + timedelta(days=90)
        record = ExceptionRecord(
            exception_id=f"EXC-{uuid.uuid4().hex[:16]}",
            rule_id=rule_id,
            rule_version=rule.rule_version,
            scope=scope,
            reason=reason,
            risk_acceptance=risk_acceptance,
            approved_by="",
            status=ExceptionStatus.REQUESTED,
            created_at=_now(),
            expires_at=expires_at,
            review_at=expires_at,
            project_id=project_id,
            profile_id=profile_id,
            evidence=evidence,
            compensating_controls=compensating_controls or [],
        )
        self.repository.create_exception(record)
        self.evidence.register_exception(exception=record)
        return record.to_dict()

    def approve(
        self,
        exception_id: str,
        *,
        approver: str,
        reason: str,
        higher_approval: bool = False,
    ) -> dict[str, Any]:
        record = self.repository.get_exception(exception_id)
        if record is None:
            raise GovernanceBlockedError(f"unknown exception {exception_id}")
        if record.expires_at is None or _now() > record.expires_at:
            self.repository.update_exception_status(exception_id, ExceptionStatus.EXPIRED)
            raise GovernanceBlockedError(
                f"exception {exception_id} has expired and cannot be approved"
            )
        rule = self.repository.get_rule(record.rule_id)
        if rule is not None and rule.level in (RuleLevel.MUST, RuleLevel.MUST_NOT):
            if not record.risk_acceptance.strip():
                raise GovernanceBlockedError(
                    f"MUST exemption {exception_id} requires explicit risk acceptance"
                )
            if rule.domain == "AES-600" and not higher_approval:
                raise GovernanceBlockedError(
                    f"security MUST exemption {exception_id} requires higher-level human approval"
                )
        self.repository.update_exception(
            exception_id, status=ExceptionStatus.APPROVED, approved_by=approver
        )
        updated = self.repository.get_exception(exception_id)
        if updated is None:
            raise GovernanceBlockedError(f"unknown exception {exception_id}")
        return updated.to_dict()

    def reject(self, exception_id: str, *, reviewer: str, reason: str) -> dict[str, Any]:
        record = self.repository.get_exception(exception_id)
        if record is None:
            raise GovernanceBlockedError(f"unknown exception {exception_id}")
        self.repository.update_exception_status(exception_id, ExceptionStatus.REJECTED)
        return self.repository.get_exception(exception_id).to_dict()  # type: ignore[union-attr]

    def revoke(self, exception_id: str, *, reviewer: str, reason: str) -> dict[str, Any]:
        record = self.repository.get_exception(exception_id)
        if record is None:
            raise GovernanceBlockedError(f"unknown exception {exception_id}")
        self.repository.update_exception_status(exception_id, ExceptionStatus.REVOKED)
        return self.repository.get_exception(exception_id).to_dict()  # type: ignore[union-attr]

    def list(self, rule_id: str | None = None) -> list[dict[str, Any]]:
        records = self.repository.list_exceptions(rule_id)
        return [
            self._expire_if_due(record).to_dict()
            for record in records
        ]

    def _expire_if_due(self, record: ExceptionRecord) -> ExceptionRecord:
        if (
            record.status is ExceptionStatus.APPROVED
            and record.expires_at is not None
            and _now() > record.expires_at
        ):
            self.repository.update_exception_status(record.exception_id, ExceptionStatus.EXPIRED)
            updated = self.repository.get_exception(record.exception_id)
            if updated is not None:
                return updated
        return record
