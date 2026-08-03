"""Gap Matrix generation from static and runtime evidence (S12 §14)."""

from __future__ import annotations

import hashlib
import uuid
from typing import Any

from aes_migration.enums import GapStatus
from aes_migration.model import Gap
from aes_migration.storage.repository import MigrationRepository


def _new_id(prefix: str) -> str:
    return f"{prefix}-" + uuid.uuid4().hex[:12].upper()


def _dedup_key(rule_id: str, description: str) -> str:
    return hashlib.sha256(f"{rule_id}|{description}".encode("utf-8")).hexdigest()[:16]


class GapMatrixService:
    """Build a deterministic Gap Matrix from audit findings and evaluations."""

    def __init__(self, repository: MigrationRepository) -> None:
        self.repository = repository

    def build(
        self,
        *,
        project_id: str,
        baseline: dict[str, Any],
        exemptions: list[dict[str, Any]] | None = None,
    ) -> dict[str, Any]:
        exemptions = exemptions or []
        exempt_rules = {item.get("rule_id") for item in exemptions}
        audit = baseline.get("audit", {})
        findings = audit.get("findings") or audit.get("checks") or []
        gaps: list[Gap] = []
        seen: set[str] = set()
        for finding in findings:
            rule_id = str(finding.get("rule_id") or finding.get("rule_id", ""))
            status = str(finding.get("status", ""))
            description = str(finding.get("description") or finding.get("message") or rule_id)
            if not rule_id:
                continue
            gap_status = GapStatus.CONFIRMED.value
            if rule_id in exempt_rules:
                gap_status = GapStatus.EXEMPTED.value
            elif status in ("NOT_CHECKED", "NOT_APPLICABLE"):
                gap_status = GapStatus.NOT_CHECKED.value if status == "NOT_CHECKED" else GapStatus.NOT_APPLICABLE.value
            elif status in ("REVIEW_REQUIRED", "WARNING"):
                gap_status = GapStatus.REVIEW_REQUIRED.value
            elif status in ("PASS", "COMPLIANT"):
                continue
            key = _dedup_key(rule_id, description)
            if key in seen:
                continue
            seen.add(key)
            gaps.append(
                Gap(
                    gap_id=f"GAP-{key.upper()}",
                    project_id=project_id,
                    baseline_id=baseline["baseline_id"],
                    rule_id=rule_id,
                    rule_version=str(finding.get("rule_version", "")),
                    profile_ids=list(baseline.get("profiles", [])),
                    source=str(finding.get("source", "static")),
                    finding_ids=[str(finding.get("finding_id", finding.get("check_id", "")))],
                    status=gap_status,
                    severity=str(finding.get("severity", "LOW")),
                    description=description,
                    current_evidence=str(finding.get("evidence", "")),
                    affected_files=list(finding.get("files") or finding.get("affected_files") or []),
                    migration_priority=1 if status == "MUST_FAIL" else 10,
                )
            )
        matrix = {
            "matrix_id": _new_id("GMX"),
            "project_id": project_id,
            "baseline_id": baseline["baseline_id"],
            "gap_count": len(gaps),
            "by_status": {
                status: sum(1 for gap in gaps if gap.status == status)
                for status in {gap.status for gap in gaps}
            },
            "immutable": True,
        }
        self.repository.save_gap_matrix(matrix, [gap.to_dict() for gap in gaps])
        return {**matrix, "gaps": [gap.to_dict() for gap in gaps]}
