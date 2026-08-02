"""Finding classification: outcome + applicability + exceptions -> Finding."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from aes_validator.model.enums import FindingStatus, Severity
from aes_validator.model.types import Evidence, Finding, RuleApplicability
from aes_validator.util import stable_hash


def _utcnow() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class FindingClassifier:
    def classify(
        self,
        *,
        audit_id: str,
        project_id: str,
        rule: dict[str, Any],
        applicability: RuleApplicability,
        status: FindingStatus,
        severity: Severity,
        confidence: float,
        message: str,
        file: str,
        start_line: int | None,
        end_line: int | None,
        evidence: list[Evidence],
        remediation: str = "",
        exception_id: str = "",
    ) -> Finding:
        if exception_id:
            status = FindingStatus.EXEMPTED
        evidence_hash = stable_hash(
            *(item.content_hash for item in evidence), length=64
        )
        finding_id = stable_hash(
            audit_id,
            rule["rule_id"],
            rule.get("rule_version", "1.0.0"),
            file,
            str(start_line),
            str(status.value),
            evidence_hash,
            length=20,
        )
        return Finding(
            finding_id=finding_id,
            audit_id=audit_id,
            rule_id=rule["rule_id"],
            rule_version=rule.get("rule_version", "1.0.0"),
            profile_ids=applicability.profile_ids,
            validator_id="",
            validator_version="",
            status=status,
            severity=severity,
            confidence=confidence,
            title=rule.get("title", rule["rule_id"]),
            message=message,
            file=file,
            start_line=start_line,
            end_line=end_line,
            start_column=None,
            end_column=None,
            evidence=evidence,
            evidence_hash=evidence_hash,
            risk=rule.get("risk", ""),
            remediation=remediation or rule.get("remediation", ""),
            exception=exception_id,
            related_findings=[],
            detected_at=_utcnow(),
        )
