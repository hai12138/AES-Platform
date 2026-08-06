"""Persistence for the S8 validator."""

from __future__ import annotations

import json
from datetime import datetime
from typing import Any

from sqlalchemy import delete, func, select

from aes_validator.model.types import Evidence, Finding, RuleApplicability
from aes_validator.storage.models import (
    AuditComparisonModel,
    AuditModel,
    AuditReportModel,
    AuditRuleApplicabilityModel,
    AuditScoreModel,
    FindingEvidenceModel,
    FindingModel,
    FindingReviewModel,
    FindingTaskAttemptModel,
    ProjectDiagnosticModel,
    ProjectLockSnapshotModel,
    ValidatorRegistryModel,
    ValidatorRunModel,
)
from aes_storage.engine import StorageHandle


def _now() -> datetime:
    return datetime.now().astimezone().replace(tzinfo=None)


def _dumps(data: Any) -> str:
    return json.dumps(data, ensure_ascii=False, sort_keys=True)


def _loads(value: str | None, default: Any) -> Any:
    if not value:
        return default
    try:
        return json.loads(value)
    except json.JSONDecodeError:
        return default


class ValidatorRepository:
    def __init__(self, handle: StorageHandle) -> None:
        self.handle = handle

    def save_audit(
        self,
        audit: dict[str, Any],
        *,
        applicability: list[RuleApplicability],
        findings: list[Finding],
        validator_runs: list[dict[str, Any]],
    ) -> None:
        with self.handle.session() as session:
            existing = session.get(AuditModel, audit["audit_id"])
            if existing is not None:
                return  # immutable audit; never overwrite
            now = _now()
            session.add(
                AuditModel(
                    id=audit["audit_id"],
                    audit_id=audit["audit_id"],
                    project_id=audit["project_id"],
                    standard_release=audit["standard_release"],
                    standard_snapshot=audit["standard_snapshot"],
                    standard_fingerprint=audit["standard_fingerprint"],
                    profile_ids=_dumps(audit["profile_ids"]),
                    profile_versions=_dumps(audit["profile_versions"]),
                    started_at=now,
                    completed_at=now,
                    status="COMPLETED",
                )
            )
            for index, item in enumerate(applicability):
                session.add(
                    AuditRuleApplicabilityModel(
                        id=f"aa-{audit['audit_id']}-{index}",
                        audit_id=audit["audit_id"],
                        rule_id=item.rule_id,
                        rule_version=item.rule_version,
                        status=item.status.value,
                        reason=item.reason,
                        profile_ids=_dumps(item.profile_ids),
                        evidence=item.evidence,
                    )
                )
            for finding in findings:
                session.add(
                    FindingModel(
                        id=f"fi-{audit['audit_id']}-{finding.finding_id[:24]}",
                        audit_id=audit["audit_id"],
                        finding_id=finding.finding_id,
                        rule_id=finding.rule_id,
                        rule_version=finding.rule_version,
                        profile_ids=_dumps(finding.profile_ids),
                        validator_id=finding.validator_id,
                        validator_version=finding.validator_version,
                        status=finding.status.value,
                        severity=finding.severity.value,
                        confidence=finding.confidence,
                        title=finding.title,
                        message=finding.message,
                        file=finding.file,
                        start_line=finding.start_line,
                        end_line=finding.end_line,
                        start_column=finding.start_column,
                        end_column=finding.end_column,
                        evidence_hash=finding.evidence_hash,
                        risk=finding.risk,
                        remediation=finding.remediation,
                        exception=finding.exception,
                        related_findings=_dumps(finding.related_findings),
                        detected_at=finding.detected_at,
                    )
                )
            # Findings must be flushed before evidence rows: SQLAlchemy does not
            # always order inserts against the non-PK unique FK target.
            session.flush()
            for finding in findings:
                for evidence in finding.evidence:
                    session.add(
                        FindingEvidenceModel(
                            id=f"fe-{audit['audit_id']}-{evidence.evidence_id[:24]}",
                            audit_id=audit["audit_id"],
                            finding_id=finding.finding_id,
                            evidence_id=evidence.evidence_id,
                            evidence_type=evidence.evidence_type.value,
                            file=evidence.file,
                            location=_dumps(evidence.location),
                            excerpt=evidence.excerpt,
                            normalized_value=evidence.normalized_value,
                            collector=evidence.collector,
                            collector_version=evidence.collector_version,
                            content_hash=evidence.content_hash,
                            redaction=evidence.redaction,
                        )
                    )
            if audit.get("score"):
                session.add(
                    AuditScoreModel(
                        id=f"as-{audit['audit_id']}",
                        audit_id=audit["audit_id"],
                        payload=_dumps(audit["score"]),
                    )
                )
            for run in validator_runs:
                session.add(
                    ValidatorRunModel(
                        id=f"vr-{audit['audit_id']}-{run['validator_id']}-{run['rule_id'][:16]}",
                        audit_id=audit["audit_id"],
                        validator_id=run["validator_id"],
                        validator_version=run["validator_version"],
                        rule_id=run["rule_id"],
                        status=run["status"],
                        duration_ms=run["duration_ms"],
                        diagnostics=_dumps(run.get("diagnostics", [])),
                    )
                )

    def get_audit(self, audit_id: str) -> dict[str, Any] | None:
        with self.handle.session() as session:
            row = session.get(AuditModel, audit_id)
            if row is None:
                return None
            applicability = [
                {
                    "rule_id": item.rule_id,
                    "rule_version": item.rule_version,
                    "status": item.status,
                    "reason": item.reason,
                    "profile_ids": _loads(item.profile_ids, []),
                    "evidence": item.evidence,
                }
                for item in session.scalars(
                    select(AuditRuleApplicabilityModel).where(
                        AuditRuleApplicabilityModel.audit_id == audit_id
                    )
                ).all()
            ]
            findings: list[dict[str, Any]] = []
            for finding in session.scalars(
                select(FindingModel).where(FindingModel.audit_id == audit_id)
            ).all():
                evidence_rows = session.scalars(
                    select(FindingEvidenceModel).where(
                        FindingEvidenceModel.finding_id == finding.finding_id
                    )
                ).all()
                findings.append(
                    {
                        "finding_id": finding.finding_id,
                        "rule_id": finding.rule_id,
                        "rule_version": finding.rule_version,
                        "profile_ids": _loads(finding.profile_ids, []),
                        "validator_id": finding.validator_id,
                        "validator_version": finding.validator_version,
                        "status": finding.status,
                        "severity": finding.severity,
                        "confidence": finding.confidence,
                        "title": finding.title,
                        "message": finding.message,
                        "file": finding.file,
                        "start_line": finding.start_line,
                        "end_line": finding.end_line,
                        "start_column": finding.start_column,
                        "end_column": finding.end_column,
                        "evidence_hash": finding.evidence_hash,
                        "risk": finding.risk,
                        "remediation": finding.remediation,
                        "exception": finding.exception,
                        "related_findings": _loads(finding.related_findings, []),
                        "detected_at": finding.detected_at,
                        "task_id": finding.task_id,
                        "fix_task_status": finding.fix_task_status,
                        "evidence": [
                            {
                                "evidence_id": evidence.evidence_id,
                                "evidence_type": evidence.evidence_type,
                                "file": evidence.file,
                                "location": _loads(evidence.location, {}),
                                "excerpt": evidence.excerpt,
                                "normalized_value": evidence.normalized_value,
                                "collector": evidence.collector,
                                "collector_version": evidence.collector_version,
                                "content_hash": evidence.content_hash,
                                "redaction": evidence.redaction,
                            }
                            for evidence in evidence_rows
                        ],
                    }
                )
            score_row = session.scalar(
                select(AuditScoreModel).where(
                    AuditScoreModel.audit_id == audit_id
                )
            )
            runs = [
                {
                    "validator_id": run.validator_id,
                    "validator_version": run.validator_version,
                    "rule_id": run.rule_id,
                    "status": run.status,
                    "duration_ms": run.duration_ms,
                }
                for run in session.scalars(
                    select(ValidatorRunModel).where(
                        ValidatorRunModel.audit_id == audit_id
                    )
                ).all()
            ]
            return {
                "audit_id": row.audit_id,
                "project_id": row.project_id,
                "standard_release": row.standard_release,
                "standard_snapshot": row.standard_snapshot,
                "standard_fingerprint": row.standard_fingerprint,
                "profile_ids": _loads(row.profile_ids, []),
                "profile_versions": _loads(row.profile_versions, {}),
                "applicability": applicability,
                "findings": findings,
                "score": _loads(score_row.payload, None) if score_row else None,
                "validator_runs": runs,
            }

    def get_review_decisions(self, audit_id: str) -> dict[str, dict[str, Any]]:
        """Return {finding_id: {decision, note, reviewed_at}} for an audit."""
        with self.handle.session() as session:
            rows = session.scalars(
                select(FindingReviewModel).where(
                    FindingReviewModel.audit_id == audit_id
                )
            ).all()
            return {
                row.finding_id: {
                    "decision": row.decision,
                    "note": row.note,
                    "reviewed_at": row.reviewed_at.isoformat() if row.reviewed_at else "",
                }
                for row in rows
            }

    def upsert_review_decision(
        self,
        *,
        audit_id: str,
        finding_id: str,
        decision: str,
        note: str,
    ) -> dict[str, Any]:
        """Idempotently record or update a finding review decision."""
        with self.handle.session() as session:
            row = session.scalar(
                select(FindingReviewModel).where(
                    FindingReviewModel.audit_id == audit_id,
                    FindingReviewModel.finding_id == finding_id,
                )
            )
            now = _now()
            if row is None:
                session.add(
                    FindingReviewModel(
                        id=f"rv-{audit_id}-{finding_id[:24]}",
                        audit_id=audit_id,
                        finding_id=finding_id,
                        decision=decision,
                        note=note,
                        reviewed_at=now,
                    )
                )
            else:
                row.decision = decision
                row.note = note
                row.reviewed_at = now
        return {
            "audit_id": audit_id,
            "finding_id": finding_id,
            "decision": decision,
            "note": note,
            "reviewed_at": now.isoformat(),
        }

    def get_finding_task_links(self, audit_id: str) -> dict[str, dict[str, Any]]:
        """Return {finding_id: {task_id, fix_task_status}} for an audit.

        Idempotent approved-findings -> repair-task linkage: the same finding
        must never spawn multiple tasks.
        """
        with self.handle.session() as session:
            rows = session.scalars(
                select(FindingModel).where(FindingModel.audit_id == audit_id)
            ).all()
            return {
                row.finding_id: {"task_id": row.task_id, "fix_task_status": row.fix_task_status or ""}
                for row in rows
            }

    def link_findings_to_task(
        self,
        audit_id: str,
        finding_ids: list[str],
        task_id: str,
        releasable_task_ids: set[str] | frozenset[str] = frozenset(),
    ) -> dict[str, dict[str, Any]]:
        """Associate the given findings with a repair task and record a new
        attempt (0020). Findings currently linked to a DIFFERENT task are only
        re-linked when that task is releasable (FAILED/CANCELLED/VOIDED/etc),
        so a failed task never permanently locks a Finding — the old attempt
        stays in the history table, never deleted."""
        linked: dict[str, dict[str, Any]] = {}
        conflicted: dict[str, dict[str, Any]] = {}
        now = _now()
        with self.handle.session() as session:
            rows = session.scalars(
                select(FindingModel).where(FindingModel.audit_id == audit_id)
            ).all()
            by_id = {row.finding_id: row for row in rows}
            for finding_id in finding_ids:
                row = by_id.get(finding_id)
                if row is None:
                    continue
                if row.task_id and row.task_id != task_id:
                    if row.task_id not in releasable_task_ids:
                        conflicted[finding_id] = {
                            "task_id": row.task_id, "fix_task_status": row.fix_task_status or "",
                        }
                        continue
                    # Releasable: the previous attempt failed/voided — relink and
                    # keep the old attempt in the history.
                if row.task_id == task_id:
                    linked[finding_id] = {"task_id": task_id, "fix_task_status": row.fix_task_status or ""}
                    continue
                row.task_id = task_id
                row.fix_task_status = "CREATED"
                # Record the attempt with the next sequence number.
                attempt_no = (
                    session.scalar(
                        select(func.count()).select_from(FindingTaskAttemptModel).where(
                            FindingTaskAttemptModel.finding_id == finding_id
                        )
                    )
                    or 0
                ) + 1
                session.add(
                    FindingTaskAttemptModel(
                        id=f"fta-{finding_id[:20]}-{attempt_no}-{now.timestamp():.0f}",
                        finding_id=finding_id,
                        audit_id=audit_id,
                        task_id=task_id,
                        attempt_no=int(attempt_no),
                        status="CREATED",
                        created_at=now,
                    )
                )
                linked[finding_id] = {
                    "task_id": task_id, "fix_task_status": "CREATED", "attempt_no": int(attempt_no),
                }
        return {"linked": linked, "conflicted": conflicted}

    def get_finding_attempts(self, audit_id: str) -> dict[str, list[dict[str, Any]]]:
        """Return {finding_id: [{task_id, attempt_no, status, created_at}]} —
        the full Finding -> Task attempt history (never deleted)."""
        with self.handle.session() as session:
            rows = session.scalars(
                select(FindingTaskAttemptModel)
                .where(FindingTaskAttemptModel.audit_id == audit_id)
                .order_by(FindingTaskAttemptModel.attempt_no.asc())
            ).all()
            out: dict[str, list[dict[str, Any]]] = {}
            for row in rows:
                out.setdefault(row.finding_id, []).append(
                    {
                        "task_id": row.task_id,
                        "attempt_no": row.attempt_no,
                        "status": row.status,
                        "created_at": row.created_at.isoformat() if row.created_at else "",
                    }
                )
            return out

    def list_audits(self, project_id: str = "") -> list[dict[str, Any]]:
        with self.handle.session() as session:
            query = select(AuditModel)
            if project_id:
                query = query.where(AuditModel.project_id == project_id)
            rows = session.scalars(query.order_by(AuditModel.started_at.desc())).all()
            return [
                {
                    "audit_id": row.audit_id,
                    "project_id": row.project_id,
                    "standard_release": row.standard_release,
                    "standard_snapshot": row.standard_snapshot,
                    "status": row.status,
                    "started_at": row.started_at,
                }
                for row in rows
            ]

    def list_audits_with_score(self, project_id: str = "") -> list[dict[str, Any]]:
        """Audit summaries enriched with the score payload (lightweight list)."""
        with self.handle.session() as session:
            query = select(AuditModel)
            if project_id:
                query = query.where(AuditModel.project_id == project_id)
            rows = session.scalars(query.order_by(AuditModel.started_at.desc())).all()
            score_rows = {
                row.audit_id: _loads(row.payload, None)
                for row in session.scalars(select(AuditScoreModel)).all()
            }
            return [
                {
                    "audit_id": row.audit_id,
                    "project_id": row.project_id,
                    "standard_release": row.standard_release,
                    "status": row.status,
                    "overall_status": (score_rows.get(row.audit_id) or {}).get(
                        "overall_status", ""
                    ),
                    "started_at": row.started_at,
                    "completed_at": row.completed_at,
                }
                for row in rows
            ]

    def save_report(self, audit_id: str, report_format: str, content: str) -> None:
        with self.handle.session() as session:
            session.execute(
                delete(AuditReportModel).where(
                    AuditReportModel.audit_id == audit_id,
                    AuditReportModel.format == report_format,
                )
            )
            session.add(
                AuditReportModel(
                    id=f"ar-{audit_id}-{report_format}",
                    audit_id=audit_id,
                    format=report_format,
                    content=content,
                    created_at=_now(),
                )
            )

    def get_report(self, audit_id: str, report_format: str) -> str | None:
        with self.handle.session() as session:
            row = session.scalar(
                select(AuditReportModel).where(
                    AuditReportModel.audit_id == audit_id,
                    AuditReportModel.format == report_format,
                )
            )
            return row.content if row else None

    def save_comparison(
        self, old_audit_id: str, new_audit_id: str, payload: dict[str, Any]
    ) -> None:
        with self.handle.session() as session:
            session.add(
                AuditComparisonModel(
                    id=f"ac-{old_audit_id}-{new_audit_id}",
                    old_audit_id=old_audit_id,
                    new_audit_id=new_audit_id,
                    payload=_dumps(payload),
                    created_at=_now(),
                )
            )

    def get_comparison(self, old_audit_id: str, new_audit_id: str) -> dict[str, Any] | None:
        with self.handle.session() as session:
            row = session.scalar(
                select(AuditComparisonModel).where(
                    AuditComparisonModel.old_audit_id == old_audit_id,
                    AuditComparisonModel.new_audit_id == new_audit_id,
                )
            )
            return _loads(row.payload, None) if row else None

    def save_lock_snapshot(self, project_id: str, lock_hash: str, lock_content: str) -> None:
        with self.handle.session() as session:
            existing = session.scalar(
                select(ProjectLockSnapshotModel).where(
                    ProjectLockSnapshotModel.project_id == project_id,
                    ProjectLockSnapshotModel.lock_hash == lock_hash,
                )
            )
            if existing is None:
                session.add(
                    ProjectLockSnapshotModel(
                        id=f"ls-{project_id}-{lock_hash[:24]}",
                        project_id=project_id,
                        lock_hash=lock_hash,
                        lock_content=lock_content,
                        created_at=_now(),
                    )
                )

    def add_diagnostic(
        self,
        project_id: str,
        *,
        scan_id: str,
        level: str,
        code: str,
        message: str,
    ) -> None:
        with self.handle.session() as session:
            session.add(
                ProjectDiagnosticModel(
                    id=f"pd-{project_id}-{code}-{message[:40]}",
                    project_id=project_id,
                    scan_id=scan_id,
                    level=level,
                    code=code,
                    message=message,
                    created_at=_now(),
                )
            )
