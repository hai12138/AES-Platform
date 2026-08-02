"""Audit service: resolution -> applicability -> validation -> scoring."""

from __future__ import annotations

import time
from datetime import datetime, timezone
from typing import Any

from aes_inspector.detectors.base import DetectorRegistry, detect_all
from aes_inspector.scan.boundary import ScanLimits, SecurityBoundary
from aes_inspector.scan.inventory import FileInventory
from aes_standards.storage.repository import StandardsRepository
from aes_validator.applicability import RuleApplicabilityResolver
from aes_validator.evidence import EvidenceCollector
from aes_validator.findings import FindingClassifier
from aes_validator.model.enums import (
    ApplicabilityStatus,
    FindingStatus,
    Severity,
)
from aes_validator.model.types import Audit, RuleApplicability
from aes_validator.project_config import (
    ProjectConfig,
    ProjectLock,
    parse_lock_yaml,
    parse_project_yaml,
)
from aes_validator.resolution import ResolvedStandard, StandardResolver
from aes_validator.scoring import ScoringPolicy
from aes_validator.util import stable_hash
from aes_validator.validators.base import (
    ValidatorContext,
    ValidatorRegistry,
    default_registry,
)


def _utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


class AuditService:
    def __init__(
        self,
        *,
        standards_repository: StandardsRepository,
        validator_registry: ValidatorRegistry | None = None,
        detector_registry: DetectorRegistry | None = None,
        validator_repository: Any = None,
        inspector_repository: Any = None,
    ) -> None:
        self.standards_repository = standards_repository
        self.validator_registry = validator_registry or default_registry()
        self.detector_registry = detector_registry
        self.validator_repository = validator_repository
        self.inspector_repository = inspector_repository
        self.resolver = StandardResolver(standards_repository)
        self.applicability = RuleApplicabilityResolver(standards_repository)
        self.classifier = FindingClassifier()
        self.scoring = ScoringPolicy()

    def audit(
        self,
        *,
        root: str | Any,
        project_id: str = "",
        user_release: str = "",
        user_profiles: list[str] | None = None,
        changed_only: bool = False,
        previous_scan_id: str = "",
        limits: ScanLimits | None = None,
        extra_ignore: list[str] | None = None,
    ) -> dict[str, Any]:
        boundary = SecurityBoundary(root)
        project_config = parse_project_yaml(boundary.root / ".aes" / "project.yaml")
        lock = parse_lock_yaml(boundary.root / ".aes" / "aes.lock")
        standard = self.resolver.resolve(
            lock=lock,
            project_config=project_config,
            user_release=user_release,
            user_profiles=user_profiles,
        )

        scan_limits = ScanLimits()
        if project_config.scan_limits:
            scan_limits = ScanLimits(
                max_files=int(project_config.scan_limits.get("max_files", scan_limits.max_files)),
                max_depth=int(project_config.scan_limits.get("max_depth", scan_limits.max_depth)),
                max_file_bytes=int(
                    project_config.scan_limits.get("max_file_bytes", scan_limits.max_file_bytes)
                ),
                max_total_bytes=int(
                    project_config.scan_limits.get("max_total_bytes", scan_limits.max_total_bytes)
                ),
            )
        ignore = list(project_config.exclude_paths) + list(extra_ignore or [])
        inventory_scan = FileInventory(
            boundary, scan_limits, extra_ignore=ignore
        )
        scan = inventory_scan.scan()
        if not project_id:
            project_id = project_config.project_id
        if not project_id:
            project_id = "PRJ-" + stable_hash(
                boundary.root.name,
                *(entry.fingerprint for entry in scan.files[:50]),
                length=16,
            ).upper()
        changed_files: list[str] = []
        if changed_only and self.validator_repository is not None:
            changed_files = self._changed_files(project_id, scan)
        else:
            changed_only = False
        detections = (
            detect_all(self.detector_registry, scan.files, scan.content)
            if self.detector_registry is not None
            else []
        )
        inventory = {
            "file_count": len(scan.files),
            "total_bytes": sum(entry.size for entry in scan.files),
            "files": [entry.rel_path for entry in scan.files[:500]],
            "fingerprints": {
                entry.rel_path: entry.fingerprint for entry in scan.files
            },
        }

        applicability = self.applicability.resolve_all(standard)
        applicable_rules = {
            item.rule_id: rule
            for rule in standard.rules
            for item in applicability
            if item.rule_id == rule["rule_id"]
            and item.status == ApplicabilityStatus.APPLICABLE
        }

        audit_id = "AUD-" + stable_hash(
            project_id,
            standard.snapshot_hash,
            str(sorted(standard.profile_ids)),
            str(len(scan.files)),
            str(sum(entry.size for entry in scan.files)),
            length=16,
        ).upper()
        started = _utcnow()
        findings = []
        validator_run_records: list[dict[str, Any]] = []
        active_exceptions = {exc["rule_id"]: exc for exc in standard.exceptions}

        for rule_id, rule in sorted(applicable_rules.items()):
            rule_applicability = next(
                item for item in applicability if item.rule_id == rule_id
            )
            validators = self.validator_registry.for_rule(rule_id)
            exception_id = active_exceptions.get(rule_id, {}).get("exception_id", "")
            if not validators:
                findings.append(
                    self.classifier.classify(
                        audit_id=audit_id,
                        project_id=project_id,
                        rule=rule,
                        applicability=rule_applicability,
                        status=FindingStatus.NOT_CHECKED,
                        severity=Severity.INFO,
                        confidence=0.0,
                        message="没有声明支持该规则的 Static Validator",
                        file="",
                        start_line=None,
                        end_line=None,
                        evidence=[],
                        exception_id=exception_id,
                    )
                )
                continue
            for validator in validators:
                run_started = time.perf_counter()
                try:
                    context = ValidatorContext(
                        project_id=project_id,
                        audit_id=audit_id,
                        rule=rule,
                        files=scan.content,
                        file_entries=scan.files,
                        inventory=inventory,
                        detections=detections,
                        standard=standard,
                        parameters=standard.parameters.get(rule_id, {}),
                        evidence=EvidenceCollector(),
                    )
                    outcome = validator.validate(context)
                except Exception as exc:  # noqa: BLE001 - validator isolation
                    findings.append(
                        self.classifier.classify(
                            audit_id=audit_id,
                            project_id=project_id,
                            rule=rule,
                            applicability=rule_applicability,
                            status=FindingStatus.ERROR,
                            severity=Severity.HIGH,
                            confidence=0.0,
                            message=f"Validator 自身失败: {exc}",
                            file="",
                            start_line=None,
                            end_line=None,
                            evidence=[],
                            exception_id=exception_id,
                        )
                    )
                    validator_run_records.append(
                        {
                            "validator_id": validator.validator_id,
                            "validator_version": validator.version,
                            "rule_id": rule_id,
                            "status": "ERROR",
                            "duration_ms": (time.perf_counter() - run_started) * 1000,
                            "diagnostics": [str(exc)],
                        }
                    )
                    continue
                findings.append(
                    self.classifier.classify(
                        audit_id=audit_id,
                        project_id=project_id,
                        rule=rule,
                        applicability=rule_applicability,
                        status=outcome.status,
                        severity=outcome.severity,
                        confidence=outcome.confidence,
                        message=outcome.message,
                        file=outcome.file,
                        start_line=outcome.start_line,
                        end_line=outcome.end_line,
                        evidence=outcome.evidence,
                        remediation=rule.get("remediation", ""),
                        exception_id=exception_id,
                    )
                )
                validator_run_records.append(
                    {
                        "validator_id": validator.validator_id,
                        "validator_version": validator.version,
                        "rule_id": rule_id,
                        "status": "COMPLETED",
                        "duration_ms": (time.perf_counter() - run_started) * 1000,
                        "diagnostics": [],
                    }
                )

        score = self.scoring.score(findings, applicability)
        audit = Audit(
            audit_id=audit_id,
            project_id=project_id,
            scan_id=f"SCAN-{stable_hash(project_id, str(len(scan.files)), length=16).upper()}",
            standard_release=standard.release_version,
            standard_snapshot=standard.snapshot_id,
            standard_fingerprint=standard.snapshot_hash,
            profile_ids=standard.profile_ids,
            profile_versions=standard.profile_versions,
            started_at=started,
            completed_at=_utcnow(),
            applicability=applicability,
            findings=findings,
            score=score,
            validator_runs=[],
        )
        audit_dict = self._audit_dict(audit, standard, project_id)
        if self.validator_repository is not None:
            if self.inspector_repository is not None:
                self.inspector_repository.upsert_project(
                    project_id,
                    name=boundary.root.name,
                    root_ref=boundary.root.name,
                )
            self.validator_repository.save_audit(
                audit_dict,
                applicability=applicability,
                findings=findings,
                validator_runs=validator_run_records,
            )
            if self.inspector_repository is not None:
                if lock.content_hash:
                    self.validator_repository.save_lock_snapshot(
                        project_id,
                        lock.content_hash,
                        "",
            )
        audit_dict["changed_only"] = bool(changed_only)
        audit_dict["changed_files"] = changed_files[:200]
        audit_dict["changed_file_count"] = len(changed_files)
        return audit_dict

    def _changed_files(self, project_id: str, scan: Any) -> list[str]:
        """File-level delta vs the project's latest persisted scan."""
        if self.inspector_repository is None:
            return [entry.rel_path for entry in scan.files]
        previous = self.inspector_repository.latest_scan(project_id)
        if previous is None:
            return [entry.rel_path for entry in scan.files]
        from sqlalchemy import select

        from aes_inspector.storage.models import ProjectFileFingerprintModel

        with self.inspector_repository.handle.session() as session:
            rows = session.execute(
                select(
                    ProjectFileFingerprintModel.rel_path,
                    ProjectFileFingerprintModel.fingerprint,
                ).where(
                    ProjectFileFingerprintModel.scan_id == previous["scan_id"]
                )
            ).all()
        previous_fingerprints = {rel: fp for rel, fp in rows}
        current_fingerprints = {
            entry.rel_path: entry.fingerprint for entry in scan.files
        }
        return sorted(
            rel
            for rel in set(previous_fingerprints) | set(current_fingerprints)
            if previous_fingerprints.get(rel) != current_fingerprints.get(rel)
        )


    def compare(
        self,
        old_audit: dict[str, Any],
        new_audit: dict[str, Any],
    ) -> dict[str, Any]:
        old_rules = {
            finding["rule_id"]: finding["status"]
            for finding in old_audit["findings"]
        }
        new_rules = {
            finding["rule_id"]: finding["status"]
            for finding in new_audit["findings"]
        }
        added = sorted(set(new_rules) - set(old_rules))
        resolved = sorted(set(old_rules) - set(new_rules))
        changed_status = sorted(
            rule
            for rule in set(old_rules) & set(new_rules)
            if old_rules[rule] != new_rules[rule]
        )
        return {
            "old_audit_id": old_audit["audit_id"],
            "new_audit_id": new_audit["audit_id"],
            "standard_changed": old_audit["standard_fingerprint"]
            != new_audit["standard_fingerprint"],
            "old_standard": old_audit["standard_release"],
            "new_standard": new_audit["standard_release"],
            "profile_changed": old_audit["profile_ids"] != new_audit["profile_ids"],
            "added_findings": added,
            "resolved_findings": resolved,
            "status_changed": changed_status,
            "old_score": old_audit["score"],
            "new_score": new_audit["score"],
            "coverage_changed": old_audit["score"]["coverage"]
            != new_audit["score"]["coverage"],
            "must_compliance_changed": old_audit["score"]["must_failed"]
            != new_audit["score"]["must_failed"],
        }

    @staticmethod
    def _audit_dict(
        audit: Audit, standard: ResolvedStandard, project_id: str
    ) -> dict[str, Any]:
        return {
            "audit_id": audit.audit_id,
            "project_id": project_id,
            "standard_release": audit.standard_release,
            "standard_snapshot": audit.standard_snapshot,
            "standard_fingerprint": audit.standard_fingerprint,
            "profile_ids": audit.profile_ids,
            "profile_versions": audit.profile_versions,
            "applicability": [
                {
                    "rule_id": item.rule_id,
                    "status": item.status.value,
                    "reason": item.reason,
                    "profile_ids": item.profile_ids,
                }
                for item in audit.applicability
            ],
            "findings": [finding.to_dict() for finding in audit.findings],
            "score": audit.score.to_dict() if audit.score else None,
            "validator_runs": [
                {
                    "validator_id": run.validator_id,
                    "status": run.status,
                    "duration_ms": round(run.duration_ms, 3),
                }
                for run in audit.validator_runs
            ],
            "started_at": audit.started_at.isoformat() if audit.started_at else "",
            "completed_at": audit.completed_at.isoformat() if audit.completed_at else "",
        }
