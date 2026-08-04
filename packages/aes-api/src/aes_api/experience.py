"""E2 experience services: project import, audit, review, dashboard (S13 E2).

Composes the existing CLI service layer (AuditService / InspectorService /
ValidatorRepository / InspectorRepository) behind a small API surface. The
rules from the E2 scope apply here:

* never invoke the ``aes`` CLI as a subprocess from the API layer;
* never delete or modify user project source through these operations;
* no automatic code modification, no model integration;
* every path that is accepted for import is validated before any scan.
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path
from typing import Any

from aes_api.version import PRODUCT_VERSION
from aes_inspector.scan.boundary import SecurityBoundary
from aes_inspector.service import InspectorService
from aes_inspector.storage.repository import InspectorRepository
from aes_validator.audit import AuditService

REVIEW_DECISIONS = ("APPROVED", "REJECTED")

# Findings that do not need a human disposition (auto-resolved / exempted).
_NO_ACTION_STATUSES = {"PASS", "EXEMPTED", "NOT_APPLICABLE"}

# File extensions -> human stack label used for the project detail.
_STACK_HINTS = {
    ".py": "Python",
    ".ts": "TypeScript",
    ".tsx": "TypeScript",
    ".js": "JavaScript",
    ".jsx": "JavaScript",
    ".go": "Go",
    ".rs": "Rust",
    ".java": "Java",
    ".kt": "Kotlin",
    ".rb": "Ruby",
    ".php": "PHP",
    ".cs": "C#",
    ".c": "C",
    ".cpp": "C++",
    ".h": "C/C++",
    ".sh": "Shell",
    ".ps1": "PowerShell",
}


class ExperienceError(Exception):
    """A user-facing E2 failure with a stable error code."""

    def __init__(self, code: str, message: str, status: int = 400) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.status = status


class E2Service:
    def __init__(self, product: Any) -> None:
        self.product = product
        self._inspector_repo: InspectorRepository | None = None
        self._audit_svc: AuditService | None = None

    # ------------------------------------------------------------------ deps

    @property
    def inspector_repo(self) -> InspectorRepository:
        if self._inspector_repo is None:
            self._inspector_repo = InspectorRepository(self.product.validator.handle)
        return self._inspector_repo

    @property
    def audit_svc(self) -> AuditService:
        if self._audit_svc is None:
            self._audit_svc = AuditService(
                standards_repository=self.product.standards.repository,
                validator_repository=self.product.validator,
                inspector_repository=self.inspector_repo,
            )
        return self._audit_svc

    # ----------------------------------------------------------- path safety

    def validate_import_path(self, raw: str) -> Path:
        """Validate a user-supplied absolute path before importing a project."""
        if not raw or not raw.strip():
            raise ExperienceError("PROJECT_PATH_REQUIRED", "请输入项目绝对路径")
        path = Path(raw.strip()).expanduser().resolve()
        if not path.exists():
            raise ExperienceError("PROJECT_PATH_NOT_FOUND", f"路径不存在：{path}")
        if not path.is_dir():
            raise ExperienceError("PROJECT_PATH_NOT_DIR", "路径不是目录")
        if not os.access(path, os.R_OK):
            raise ExperienceError("PROJECT_PATH_NOT_READABLE", "无读取权限")
        if self._is_forbidden_root(path):
            raise ExperienceError(
                "PROJECT_PATH_FORBIDDEN", "不允许导入系统、用户主目录或应用目录"
            )
        if self._is_within_aes_dirs(path):
            raise ExperienceError("PROJECT_PATH_AES_DATA", "不允许导入 AES 数据目录")
        existing = self.inspector_repo.get_project_by_path(str(path))
        if existing is not None:
            raise ExperienceError(
                "PROJECT_ALREADY_IMPORTED",
                f"该项目已导入：{existing['project_id']}",
                status=409,
            )
        return path

    def _is_forbidden_root(self, path: Path) -> bool:
        if path == path.anchor:
            return True
        if path == Path.home():
            return True
        # Reject imports under system directories (Windows / Program Files).
        # Projects under the user's home subfolders (C:\Users\me\projects) are
        # normal and allowed; only the home directory itself is forbidden.
        system_roots: list[Path] = []
        for env in ("WINDIR", "ProgramFiles", "ProgramFiles(x86)"):
            value = os.environ.get(env)
            if value:
                system_roots.append(Path(value).resolve())
        for base in system_roots:
            if path == base or path.is_relative_to(base):
                return True
        return False

    def _is_within_aes_dirs(self, path: Path) -> bool:
        dirs = self.product.dirs
        protected = [
            dirs.install,
            dirs.data,
            dirs.config,
            dirs.cache,
            dirs.logs,
            dirs.artifacts,
            dirs.backups,
            dirs.runtime,
            dirs.updates,
            dirs.temporary,
        ]
        for base in protected:
            if path == base or path.is_relative_to(base):
                return True
        return False

    @staticmethod
    def _stored_project_path(record: dict[str, Any]) -> Path:
        """Resolve a stored project's path or raise a clear re-import error."""
        raw = record.get("root_path") or ""
        path = Path(raw).expanduser().resolve()
        if not raw or not path.is_dir():
            raise ExperienceError("PROJECT_PATH_MISSING", "项目路径不可用，请重新导入", status=409)
        return path

    def _revalidate_stored_path(self, path: Path) -> None:
        """Re-apply import-time guards on a stored path before re-scanning.

        The directory could have been swapped (e.g. a junction to a system
        tree) since import; re-check so a refresh/audit never walks outside
        the originally validated boundary.
        """
        if self._is_forbidden_root(path):
            raise ExperienceError("PROJECT_PATH_FORBIDDEN", "项目路径现在是系统/应用目录，拒绝扫描")
        if self._is_within_aes_dirs(path):
            raise ExperienceError("PROJECT_PATH_AES_DATA", "项目路径现在是 AES 数据目录，拒绝扫描")

    # ---------------------------------------------------------------- import

    def import_project(self, raw: str) -> dict[str, Any]:
        path = self.validate_import_path(raw)
        inspector = InspectorService(self.inspector_repo)
        result = inspector.inspect(str(path))
        project_id = result["project_id"]
        # Record the full absolute path (inspect upserts name/root_ref only).
        self.inspector_repo.upsert_project(
            project_id,
            name=path.name,
            root_ref=path.name,
            root_path=str(path),
        )
        return self.get_project(project_id)

    # --------------------------------------------------------------- projects

    def list_projects(self) -> list[dict[str, Any]]:
        records = self.inspector_repo.list_projects()
        audits_by_project: dict[str, list[dict[str, Any]]] = {}
        for audit in self.product.validator.list_audits_with_score():
            audits_by_project.setdefault(audit["project_id"], []).append(audit)
        return [
            {
                "project_id": record["project_id"],
                "name": record["name"],
                "path": record.get("root_path") or "",
                "imported_at": record.get("created_at"),
                "last_audit": (audits_by_project.get(record["project_id"]) or [None])[0],
                "pending_review": self._pending_review(record["project_id"]),
            }
            for record in records
        ]

    def get_project(self, project_id: str) -> dict[str, Any]:
        record = self.inspector_repo.get_project(project_id)
        if record is None:
            raise ExperienceError("PROJECT_NOT_FOUND", "项目不存在", status=404)
        audits = self.product.validator.list_audits_with_score(project_id)
        last_audit = audits[0] if audits else None
        stack, git = self._project_meta(record)
        return {
            "project_id": project_id,
            "name": record["name"],
            "path": record.get("root_path") or "",
            "detected_stack": stack,
            "git_branch": git["branch"],
            "git_dirty": git["dirty"],
            "test_command": "",
            "imported_at": record.get("created_at"),
            "last_audit": last_audit,
            "pending_review": self._pending_review(project_id),
        }

    def refresh_project(self, project_id: str) -> dict[str, Any]:
        record = self.inspector_repo.get_project(project_id)
        if record is None:
            raise ExperienceError("PROJECT_NOT_FOUND", "项目不存在", status=404)
        path = self._stored_project_path(record)
        # Re-run the import-time guards on the resolved stored path (TOCTOU:
        # the directory may have been swapped for a junction since import).
        self._revalidate_stored_path(path)
        inspector = InspectorService(self.inspector_repo)
        # Declared identity keeps refresh on the same project row even when the
        # derived project_id would change (e.g. projects without a manifest).
        result = inspector.inspect(str(path), declared_project_id=project_id)
        self.inspector_repo.upsert_project(
            project_id, name=path.name, root_ref=path.name, root_path=str(path)
        )
        return self.get_project(project_id)

    def remove_project(self, project_id: str) -> dict[str, Any]:
        """Remove the project RECORD only; never touches the user's source."""
        record = self.inspector_repo.get_project(project_id)
        if record is None:
            raise ExperienceError("PROJECT_NOT_FOUND", "项目不存在", status=404)
        with self.product.validator.handle.session() as session:
            from sqlalchemy import delete

            from aes_inspector.storage.models import ProjectModel

            session.execute(delete(ProjectModel).where(ProjectModel.project_id == project_id))
        return {"project_id": project_id, "removed": True}

    def open_project(self, project_id: str) -> dict[str, Any]:
        """Desktop 'open folder' for the project's validated path (no source write)."""
        record = self.inspector_repo.get_project(project_id)
        if record is None:
            raise ExperienceError("PROJECT_NOT_FOUND", "项目不存在", status=404)
        path = self._stored_project_path(record)
        self._revalidate_stored_path(path)
        open_path(str(path))
        return {"project_id": project_id, "opened": True}

    def open_logs(self) -> dict[str, Any]:
        open_path(str(self.product.dirs.logs))
        return {"opened": True}

    def open_workspace(self) -> dict[str, Any]:
        open_path(str(self.product.dirs.install))
        return {"opened": True}

    # ----------------------------------------------------------------- audits

    def create_audit(self, project_id: str) -> dict[str, Any]:
        record = self.inspector_repo.get_project(project_id)
        if record is None:
            raise ExperienceError("PROJECT_NOT_FOUND", "项目不存在", status=404)
        path = self._stored_project_path(record)
        # Re-run the import-time guards on the resolved stored path.
        self._revalidate_stored_path(path)
        # The DB schema auto-migrates at startup, but the standard release is
        # only seeded by setup_run. Ensure it so an audit never fails with a
        # cryptic "no standard release" error; seeding is idempotent.
        self.product.ensure_standard_release()
        try:
            # Pass the imported project_id explicitly so the audit is recorded
            # under the same project identity (the audit service's own default
            # derivation differs from the inspector's).
            return self.audit_svc.audit(root=path, project_id=project_id)
        except ExperienceError:
            raise
        except Exception as exc:  # noqa: BLE001 - surface a stable, non-traceback error
            raise ExperienceError("AUDIT_FAILED", f"审计执行失败：{exc}", status=500) from exc

    def list_audits(self, project_id: str = "") -> list[dict[str, Any]]:
        audits = self.product.validator.list_audits_with_score(project_id)
        for audit in audits:
            audit["pending_review"] = self._pending_review_for_audit(audit["audit_id"])
        return audits

    def get_audit(self, audit_id: str) -> dict[str, Any]:
        audit = self.product.validator.get_audit(audit_id)
        if audit is None:
            raise ExperienceError("AUDIT_NOT_FOUND", "审计不存在", status=404)
        audit["pending_review"] = self._pending_review_for_audit(audit_id)
        return audit

    # ----------------------------------------------------------------- review

    def get_review(self, audit_id: str) -> dict[str, Any]:
        audit = self.get_audit(audit_id)
        decisions = self.product.validator.get_review_decisions(audit_id)
        findings: list[dict[str, Any]] = []
        for finding in audit["findings"]:
            decision = decisions.get(finding["finding_id"])
            requires_action = finding["status"] not in _NO_ACTION_STATUSES
            findings.append(
                {
                    "finding_id": finding["finding_id"],
                    "rule_id": finding["rule_id"],
                    "title": finding["title"],
                    "severity": finding["severity"],
                    "status": finding["status"],
                    "category": finding["rule_id"],
                    "description": finding["message"],
                    "file_path": finding["file"],
                    "line_or_location": (
                        f"{finding.get('start_line') or ''}-{finding.get('end_line') or ''}".strip(
                            "-"
                        )
                        or None
                    ),
                    "evidence": finding["evidence"],
                    "recommendation": finding["remediation"],
                    "risk": finding["risk"],
                    "requires_action": requires_action,
                    "decision": decision["decision"] if decision else None,
                    "note": decision["note"] if decision else "",
                }
            )
        requires_action_count = sum(1 for f in findings if f["requires_action"])
        # Only decisions on actionable findings count towards review progress.
        # (Legacy data may hold decisions on PASS/EXEMPTED/NOT_APPLICABLE
        # findings from before that was disallowed.)
        reviewed_count = sum(
            1 for f in findings if f["requires_action"] and f["decision"] is not None
        )
        return {
            "audit_id": audit_id,
            "project_id": audit["project_id"],
            "status": (audit.get("score") or {}).get("overall_status", ""),
            "findings": findings,
            "pending_review": max(0, requires_action_count - reviewed_count),
            "reviewed_count": reviewed_count,
            "total_requires_action": requires_action_count,
        }

    def apply_review(
        self, audit_id: str, finding_id: str, decision: str, note: str = ""
    ) -> dict[str, Any]:
        if decision not in REVIEW_DECISIONS:
            raise ExperienceError("INVALID_REVIEW_DECISION", "无效的审查决策")
        audit = self.get_audit(audit_id)
        valid_ids = {f["finding_id"] for f in audit["findings"]}
        if finding_id not in valid_ids:
            raise ExperienceError("FINDING_NOT_FOUND", "发现项不存在", status=404)
        target = next(f for f in audit["findings"] if f["finding_id"] == finding_id)
        if target["status"] in _NO_ACTION_STATUSES:
            raise ExperienceError(
                "FINDING_NOT_REVIEWABLE", "该发现项无需审查（已自动解决）", status=409
            )
        saved = self.product.validator.upsert_review_decision(
            audit_id=audit_id,
            finding_id=finding_id,
            decision=decision,
            note=note,
        )
        return {"decision": saved, "review": self.get_review(audit_id)}

    # -------------------------------------------------------------- dashboard

    def dashboard(self) -> dict[str, Any]:
        projects = self.list_projects()
        setup = self.product.setup_status()
        health = self.product.health.check()
        dirs = self.product.dirs
        audits = self.product.validator.list_audits_with_score()[:5]
        pending = self._total_pending_reviews()
        return {
            "service_status": health["overall"],
            "product_version": PRODUCT_VERSION,
            "workspace_status": "READY" if setup["initialized"] else "SETUP_REQUIRED",
            "workspace_path": str(dirs.install),
            "data_directory": str(dirs.data),
            "log_directory": str(dirs.logs),
            "launcher_log_path": str(dirs.logs / "launcher.log"),
            "backend_log_path": str(dirs.logs / "backend.log"),
            "project_count": len(projects),
            "recent_audits": audits,
            "pending_reviews": pending,
        }

    # ---------------------------------------------------------------- helpers

    def _pending_review(self, project_id: str) -> int:
        audits = self.product.validator.list_audits_with_score(project_id)
        if not audits:
            return 0
        return self._pending_review_for_audit(audits[0]["audit_id"])

    def _pending_review_for_audit(self, audit_id: str) -> int:
        audit = self.product.validator.get_audit(audit_id)
        if audit is None:
            return 0
        decisions = self.product.validator.get_review_decisions(audit_id)
        requires_action = sum(
            1
            for f in audit["findings"]
            if f["status"] not in _NO_ACTION_STATUSES
        )
        # Only decisions on actionable findings count (legacy rows on
        # PASS/EXEMPTED/NOT_APPLICABLE findings must not reduce pending).
        reviewed = sum(
            1
            for f in audit["findings"]
            if f["status"] not in _NO_ACTION_STATUSES
            and decisions.get(f["finding_id"]) is not None
        )
        return max(0, requires_action - reviewed)

    def _total_pending_reviews(self) -> int:
        total = 0
        for audit in self.product.validator.list_audits_with_score():
            total += self._pending_review_for_audit(audit["audit_id"])
        return total

    def _project_meta(
        self, record: dict[str, Any]
    ) -> tuple[str, dict[str, Any]]:
        path = Path(record.get("root_path") or "")
        branch, dirty = "", False
        if path.is_dir():
            branch = self._git_branch(path)
            dirty = self._git_dirty(path)
        return self._detect_stack(record["project_id"]), {"branch": branch, "dirty": dirty}

    @staticmethod
    def _git_branch(path: Path) -> str:
        try:
            head = (path / ".git" / "HEAD").read_text(encoding="utf-8").strip()
            if head.startswith("ref:"):
                return head[4:].strip().rsplit("/", 1)[-1]
            return head[:12]
        except OSError:
            return ""

    @staticmethod
    def _git_dirty(path: Path) -> bool:
        try:
            proc = subprocess.run(
                ["git", "-C", str(path), "status", "--porcelain"],
                capture_output=True,
                text=True,
                timeout=3,
                check=False,
                encoding="utf-8",
                errors="replace",
            )
            return bool(proc.stdout.strip())
        except (OSError, subprocess.SubprocessError):
            return False

    def _detect_stack(self, project_id: str) -> str:
        latest = self.inspector_repo.latest_scan(project_id)
        if latest is None:
            return ""
        inventory = self.inspector_repo.get_inventory(latest["scan_id"]) or {}
        capabilities = inventory.get("capabilities")
        if isinstance(capabilities, list) and capabilities:
            labels = [
                item.get("label", item.get("capability", ""))
                for item in capabilities
                if isinstance(item, dict)
            ]
            if labels:
                return ", ".join(sorted(set(labels))[:5])
        # Fallback: derive from scanned file extensions.
        try:
            from sqlalchemy import select

            from aes_inspector.storage.models import ProjectFileModel

            with self.inspector_repo.handle.session() as session:
                rows = session.scalars(
                    select(ProjectFileModel.rel_path).where(
                        ProjectFileModel.scan_id == latest["scan_id"]
                    )
                ).all()
            hints: set[str] = set()
            for rel in rows:
                suffix = Path(rel).suffix.lower()
                if suffix in _STACK_HINTS:
                    hints.add(_STACK_HINTS[suffix])
            return ", ".join(sorted(hints)) if hints else ""
        except Exception:  # noqa: BLE001
            return ""


def open_path(path: str) -> bool:
    """Best-effort desktop 'open folder' for a validated project/workspace path."""
    target = Path(path).expanduser().resolve()
    if not target.is_dir():
        raise ExperienceError("PROJECT_PATH_MISSING", "路径不可用")
    if os.name == "nt":
        try:
            os.startfile(str(target))  # type: ignore[attr-defined]
            return True
        except OSError as exc:
            raise ExperienceError("OPEN_FAILED", f"无法打开目录：{exc}", status=500) from exc
    if sys.platform == "darwin":
        subprocess.Popen(["open", str(target)])
    else:
        subprocess.Popen(["xdg-open", str(target)])
    return True
