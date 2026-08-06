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

# Materialized experience demo project (mirrors examples/aes-demo-project).
# The demo client intentionally has no explicit timeout so the first Agent
# Coding task has a real improvement to make.
_DEMO_PYPROJECT = """[project]
name = "aes-demo-project"
version = "0.1.0"
description = "AES Lab experience demo project: minimal httpx client with an intentional improvement point"
requires-python = ">=3.12"
dependencies = [
    "httpx>=0.27",
]

[project.optional-dependencies]
dev = [
    "pytest>=8.0",
]

[build-system]
requires = ["setuptools>=68"]
build-backend = "setuptools.build_meta"

[tool.setuptools.packages.find]
where = ["src"]

[tool.pytest.ini_options]
testpaths = ["tests"]
addopts = "-q"
pythonpath = ["src"]
"""

_DEMO_INIT = '''"""AES Lab experience demo project."""

__version__ = "0.1.0"
'''

_DEMO_CLIENT = '''"""Minimal HTTP client used by the AES Lab experience task."""

from __future__ import annotations

import httpx


def get_status(url: str) -> int:
    """Fetch a URL and return its HTTP status code.

    Intentional improvement point: this request does not yet set an explicit
    timeout. The experience task asks for explicit connect and read timeouts.
    """
    response = httpx.get(url)
    response.raise_for_status()
    return response.status_code
'''

_DEMO_TEST = '''"""Baseline tests for the AES demo project (offline, mock-based)."""

from __future__ import annotations

import httpx

from aes_demo.client import get_status


def test_get_status_ok_with_mock(monkeypatch) -> None:
    """The client returns the status code without touching the network."""

    captured: dict[str, object] = {}

    def fake_get(url: str, **kwargs):
        captured["url"] = url
        captured["kwargs"] = kwargs
        return httpx.Response(200, request=httpx.Request("GET", url))

    monkeypatch.setattr(httpx, "get", fake_get)

    assert get_status("https://example.invalid/health") == 200
    assert captured["url"] == "https://example.invalid/health"
'''

_DEMO_README = """# AES Demo Project

这是一个用于 AES Lab 体验的最小 Python 项目。它足够小，不访问真实网络，
不需要 API Key，初始测试全部通过。

## 项目结构

```text
aes-demo-project/
├── README.md
├── TASK.md
├── pyproject.toml
├── src/
│   └── aes_demo/
│       ├── __init__.py
│       └── client.py
└── tests/
    └── test_client.py
```

## 第一次 Agent Coding 任务

任务目标见 `TASK.md`：为 HTTP 客户端设置显式超时并补充单元测试。

## 预期结果

- `src/aes_demo/client.py`：`httpx.get` 使用显式 `httpx.Timeout`（connect + read）；
- `tests/test_client.py`：新增测试，验证超时参数被实际传递；
- 测试全部通过（`pytest`）。

## 成功判断标准

在 AES Lab 中执行任务后：

1. Diff 只涉及 `src/aes_demo/client.py` 与 `tests/test_client.py`；
2. 测试通过（pytest exit 0）；
3. Review 结论为通过。
"""

_DEMO_TASK = """# 体验任务：为 HTTP 客户端设置显式超时

## 目标

修改示例项目中的 HTTP 客户端，为 `httpx` 请求设置明确的连接超时和读取
超时，补充对应单元测试，并输出变更说明。

## 允许修改的文件

```text
src/aes_demo/client.py
tests/test_client.py
```

## 禁止修改的文件

```text
pyproject.toml
README.md
TASK.md
其它任何未列出的文件
```

## 预期结果

1. `httpx.get(url)` 传入显式 `httpx.Timeout(connect=..., read=...)`；
2. 新增单元测试验证超时参数被实际传递（使用 Mock，不发起真实网络请求）；
3. 测试全部通过。

## 成功判断标准

- Diff 只包含两个允许修改的文件；
- 测试通过（exit 0）；
- AES Lab Review 结论为通过。
"""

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
    """A user-facing E2 failure with a stable error code and an actionable hint."""

    def __init__(self, code: str, message: str, status: int = 400, hint: str = "") -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.status = status
        self.hint = hint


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
                "PROJECT_PATH_FORBIDDEN",
                "不允许导入系统、用户主目录或应用目录",
                hint="请选择一个独立的项目目录（例如 C:\\Users\\你\\projects\\my-project），"
                "AES 不会修改你的源码，只读取并建立清单。",
            )
        if self._is_within_aes_dirs(path):
            raise ExperienceError(
                "PROJECT_PATH_AES_DATA",
                "该项目位于 AES 安装/数据目录内，不允许直接导入",
                hint="原因：导入 AES 自身目录会绕过目录边界保护，可能导致审计扫描自身。"
                "解决：把项目复制到独立目录（例如 C:\\Users\\你\\projects\\my-project），"
                "或使用「创建体验项目 / 创建新项目」让 AES 在工作区为你生成项目。",
            )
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
        # The user workspace is the designated importable/auditable area (AES
        # materializes demo and scaffold projects there); never treat it as an
        # AES internal directory even though it may sit under the install root
        # in dev/test layouts.
        workspace = getattr(dirs, "workspace", None)
        if workspace is not None and (path == workspace or path.is_relative_to(workspace)):
            return False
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
            raise ExperienceError(
                "PROJECT_PATH_FORBIDDEN",
                "项目路径现在是系统/应用目录，拒绝扫描",
                hint="原因：项目目录在导入后被移动或替换成了系统/应用目录。"
                "解决：移除该项目后重新导入一个独立目录。",
            )
        if self._is_within_aes_dirs(path):
            raise ExperienceError(
                "PROJECT_PATH_AES_DATA",
                "项目路径现在是 AES 数据目录，拒绝扫描",
                hint="原因：项目位于 AES 安装/数据目录内，为保护目录边界而拒绝审计。"
                "解决：将项目复制到独立目录（如 C:\\Users\\你\\projects\\...）后重新导入。",
            )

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
        attempts = self.product.validator.get_finding_attempts(audit_id)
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
                    "task_id": finding.get("task_id"),
                    "fix_task_status": finding.get("fix_task_status", ""),
                    "attempts": attempts.get(finding["finding_id"], []),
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

    def apply_review_batch(
        self,
        audit_id: str,
        decision: str,
        *,
        finding_ids: list[str] | None = None,
        filter: dict[str, Any] | None = None,
        note: str = "",
    ) -> dict[str, Any]:
        """Bulk approve/reject with an optional filter (S13 §6).

        ``finding_ids`` selects explicitly; otherwise the ``filter`` map picks
        the actionable subset by severity / category (rule_id) / file. Every
        application is a plain upsert (idempotent). AES only records decisions
        here — it never modifies code or starts an Agent.
        """
        if decision not in REVIEW_DECISIONS:
            raise ExperienceError("INVALID_REVIEW_DECISION", "无效的审查决策")
        review = self.get_review(audit_id)
        targets = review["findings"]
        if finding_ids:
            wanted = set(finding_ids)
            targets = [f for f in targets if f["finding_id"] in wanted]
        else:
            flt = filter or {}
            if flt.get("severity"):
                targets = [f for f in targets if f["severity"] == flt["severity"]]
            if flt.get("category"):
                targets = [f for f in targets if f["category"] == flt["category"]]
            if flt.get("file"):
                targets = [f for f in targets if flt["file"] in (f.get("file_path") or "")]
        applied: list[dict[str, Any]] = []
        for finding in targets:
            if not finding["requires_action"] or finding["decision"] == decision:
                continue
            saved = self.product.validator.upsert_review_decision(
                audit_id=audit_id, finding_id=finding["finding_id"], decision=decision, note=note
            )
            applied.append(saved)
        return {"applied": applied, "review": self.get_review(audit_id)}

    # ------------------------------------------------------- review guidance

    def review_guidance(self) -> dict[str, Any]:
        """Explain what Approve / Reject mean, so a decision is never a
        meaningless status flip (S13 Usability Repair §4).

        AES only records the user's decision here; it never modifies code, never
        starts an Agent and never creates tasks on its own. Both outcomes keep
        every Finding and its evidence.
        """
        return {
            "approve": {
                "what_happens": [
                    "记录你的决策（该发现项标记为「已批准」）。",
                    "该发现项从「待处理」中移除。",
                    "AES 不会自动修改任何代码，也不会自动启动 Agent。",
                ],
                "next_steps": [
                    "创建一个修复任务：AES 会把已批准发现项汇总为任务目标，"
                    "生成计划、经你批准后由 Agent Host 修改代码。",
                    "或者直接进入 Agent 执行：在任务页面创建任务并走「计划→批准→执行」流程。",
                ],
                "undo": "可以随时在审查页对该发现项重新决策（重新批准或拒绝），状态会更新。",
            },
            "reject": {
                "what_happens": [
                    "记录你的拒绝原因（该发现项标记为「已拒绝」）。",
                    "该发现项标记为不执行，不再出现在待处理列表中。",
                    "Findings 与证据原样保留，可供复核。",
                ],
                "next_steps": [
                    "无需进一步操作：该发现项不会被纳入修复任务。",
                    "若误拒绝，可在此重新决策。",
                ],
                "undo": "拒绝只是记录，不会删除证据；随时可以重新处理。",
            },
            "never_automatic": (
                "未经计划确认，AES 不会自动修改代码或启动 Agent。"
                "所有代码变更都发生在任务流程中：先生成计划→你批准计划→才执行。"
            ),
        }

    def _approved_findings(self, audit_id: str, finding_ids: list[str]) -> list[dict[str, Any]]:
        review = self.get_review(audit_id)
        by_id = {f["finding_id"]: f for f in review["findings"]}
        selected = [by_id[fid] for fid in finding_ids if fid in by_id]
        actionable = [f for f in selected if f["requires_action"] and f["decision"] == "APPROVED"]
        if not actionable:
            raise ExperienceError(
                "FIX_TASK_NO_FINDINGS",
                "没有可纳入修复任务的已批准发现项",
                hint="请先在审查页批准至少一个需要处理的发现项，然后再创建修复任务。",
            )
        return actionable

    def build_fix_task_draft(
        self, audit_id: str, finding_ids: list[str], *, execution_profile_id: str = ""
    ) -> dict[str, Any]:
        """Build a REVIEWABLE repair-task draft (S13 §6) without writing anything.

        The user previews and adjusts the draft, then calls create_fix_task to
        persist it — AES never starts an Agent from a draft.
        """
        actionable = self._approved_findings(audit_id, finding_ids)
        review = self.get_review(audit_id)
        e3 = self.product.e3
        titles = "；".join(f["title"] for f in actionable)
        files = sorted({f["file_path"] for f in actionable if f["file_path"]})
        allowed = files or ["src", "tests"]
        profile_name = ""
        if execution_profile_id:
            profile = e3.repo.get_execution_profile(execution_profile_id)
            if profile:
                profile_name = profile["name"]
        return {
            "audit_id": audit_id,
            "project_id": review["project_id"],
            "finding_ids": [f["finding_id"] for f in actionable],
            "findings": [
                {
                    "finding_id": f["finding_id"],
                    "rule_id": f["rule_id"],
                    "title": f["title"],
                    "severity": f["severity"],
                    "file_path": f.get("file_path"),
                    "recommendation": f.get("recommendation", ""),
                    "task_id": f.get("task_id"),
                }
                for f in actionable
            ],
            "goal": (
                f"修复以下已批准的审计发现项：\n{titles}\n\n"
                f"来源审计：{audit_id}\n"
                "请在允许的文件范围内修改，补充或更新测试，并确保测试通过。"
            ),
            "files_allowed": allowed,
            "acceptance_criteria": [
                "测试命令退出码为 0（AES 独立执行）",
                "所有已批准的审计发现项被修复（含回归测试）",
            ],
            "test_command": "pytest tests -q",
            "priority": "MEDIUM",
            "execution_profile_id": execution_profile_id,
            "execution_profile_name": profile_name,
            "max_rounds": 3,
            "budget": {"max_model_requests": 20, "allow_paid_overage": False},
            "already_linked": [f for f in actionable if f.get("task_id")],
        }

    # A linked task releases its Findings back into the governance loop when it
    # reaches a terminal FAILED/CANCELLED/VOIDED state (S13 §4). ACTIVE/RUNNING
    # and COMPLETED tasks keep the association.
    RELEASABLE_TASK_STATUS = {
        "FAILED", "CANCELLED", "VOIDED", "FAILED_CONFIGURATION",
        "FAILED_PRECHECK", "BUDGET_EXHAUSTED", "POLICY_VIOLATION",
    }

    def create_fix_task(
        self,
        audit_id: str,
        finding_ids: list[str],
        *,
        execution_profile_id: str = "",
        priority: str = "MEDIUM",
        max_rounds: int = 3,
        test_command: str = "",
    ) -> dict[str, Any]:
        """Turn approved findings into a repair task (no execution yet).

        - findings with no current task OR whose current task is
          FAILED/CANCELLED/VOIDED -> create a NEW attempt (unlock).
        - findings whose current task is ACTIVE/RUNNING or COMPLETED -> keep the
          association (never duplicated).
        - full attempt history is preserved (Finding -> attempt 1 -> attempt 2).
        """
        review = self.get_review(audit_id)
        actionable = self._approved_findings(audit_id, finding_ids)
        e3 = self.product.e3

        new_findings: list[dict[str, Any]] = []
        kept_linked: list[dict[str, Any]] = []
        releasable: set[str] = set()
        for f in actionable:
            linked_task_id = f.get("task_id")
            if not linked_task_id:
                new_findings.append(f)
                continue
            try:
                linked_task = e3.get_task(linked_task_id)
                status = (linked_task or {}).get("status", "")
            except Exception:  # noqa: BLE001 - treat an unknown task as unlocked
                status = "FAILED"
            if status in self.RELEASABLE_TASK_STATUS:
                new_findings.append(f)
                releasable.add(linked_task_id)
            else:
                kept_linked.append(f)

        if not new_findings:
            if not kept_linked:
                raise ExperienceError("FIX_TASK_NO_FINDINGS", "没有可纳入修复任务的已批准发现项")
            first = e3.get_task(kept_linked[0]["task_id"])
            return {
                "task": first,
                "actionable": [],
                "linked": {},
                "conflicted": {},
                "already_linked": [f["finding_id"] for f in kept_linked],
                "idempotent": True,
                "priority": str(priority or "MEDIUM"),
                "execution_profile_id": execution_profile_id,
            }
        titles = "；".join(f["title"] for f in new_findings)
        files = sorted({f["file_path"] for f in new_findings if f["file_path"]})
        allowed = files or ["src", "tests"]
        task = e3.create_task(
            project_id=review["project_id"],
            title=f"修复审计 {audit_id} 的 {len(new_findings)} 个已批准发现项",
            goal=(
                f"修复以下已批准的审计发现项：\n{titles}\n\n"
                f"来源审计：{audit_id}\n"
                "请在允许的文件范围内修改，补充或更新测试，并确保测试通过。"
            ),
            files_allowed=allowed,
            test_command=test_command,
            max_rounds=int(max_rounds or 3),
        )
        # Idempotent linkage: releasable (failed/voided) previous attempts are
        # re-linked to the new task; old attempts stay in the history table.
        linkage = self.product.validator.link_findings_to_task(
            audit_id, [f["finding_id"] for f in new_findings], task["task_id"],
            releasable_task_ids=releasable,
        )
        return {
            "task": task,
            "actionable": [f["finding_id"] for f in new_findings],
            "linked": linkage["linked"],
            "conflicted": linkage["conflicted"],
            "already_linked": [f["finding_id"] for f in kept_linked],
            "released_from": sorted(releasable),
            "priority": str(priority or "MEDIUM"),
            "execution_profile_id": execution_profile_id,
        }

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

    # --------------------------------------------------------------- onboarding

    ONBOARDING_SETTING_KEY = "experience.onboarding.dismissed"

    def onboarding_status(self) -> dict[str, Any]:
        """First-run experience: a 5-step guided path so a fresh user never
        lands on an empty dashboard.

        Steps are computed from live state (registries / provider config /
        projects / completed task runs). Nothing here is brand-specific.
        """
        e3 = self.product.e3  # lazily builds the E3 orchestration
        settings = {
            s.get("key"): s.get("value")
            for s in self.product.product_repository.list_product_settings()
        }
        dismissed = settings.get(self.ONBOARDING_SETTING_KEY) == "1"
        projects = self.list_projects()
        hosts = e3.list_agent_hosts()
        profiles = e3.list_execution_profiles()
        tasks = e3.repo.list_tasks()
        completed_run = False
        for task in tasks:
            for run in e3.repo.list_runs(task["task_id"]):
                if run["status"] == "COMPLETED":
                    completed_run = True
                    break
            if completed_run:
                break

        # Provider step completion is computed from the REAL conditions (S13 §5):
        # at least one ENABLED real (non-deterministic) model connection that is
        # either tested-successfully OR explicitly allowed untested, and assigned
        # to a required model role (planning/any). No browser temp state.
        connections = e3.list_model_connections()
        real_enabled = [
            c for c in connections
            if c.get("enabled") and c.get("provider_type") != "deterministic"
        ]
        tested = [
            c for c in real_enabled
            if (c.get("last_test_result") or {}).get("success")
        ]
        allowed_untested = [c for c in real_enabled if c.get("allow_untested")]
        usable = [
            c for c in real_enabled
            if (c.get("last_test_result") or {}).get("success") or c.get("allow_untested")
        ]
        provider_done = any(c.get("purpose") in ("planning", "any") for c in usable)
        provider_step_detail: list[str] = []
        if not real_enabled:
            provider_step_detail.append("尚未创建可用的真实模型连接")
        elif not tested and not allowed_untested:
            provider_step_detail.append("模型连接已创建，但尚未测试（或明确允许未测试）")
        elif not any(c.get("purpose") in ("planning", "any") for c in usable):
            provider_step_detail.append("模型连接已创建，但尚未设置为 AES 规划模型")
        else:
            provider_step_detail.append("模型连接已就绪")

        steps = [
            {
                "key": "env",
                "label": "环境检测",
                "description": "检测可用的 Agent Host 与执行环境",
                "done": True,
                "action": "检测 Host",
                "href": "/hosts",
            },
            {
                "key": "agent",
                "label": "Agent 配置",
                "description": "选择执行配置（Host + Provider + 模型）",
                "done": bool(profiles),
                "action": "配置执行配置",
                "href": "/execution-profiles",
            },
            {
                "key": "provider",
                "label": "模型服务配置",
                "description": "配置至少一个已启用的真实模型连接（测试通过或允许未测试）并分配到所需角色",
                "done": provider_done,
                "detail": "；".join(provider_step_detail),
                "action": "配置模型服务",
                "href": "/providers",
            },
            {
                "key": "project",
                "label": "导入体验项目",
                "description": "创建并导入示例项目（无需源码仓库）",
                "done": bool(projects),
                "action": "创建体验项目",
                "href": "/welcome?step=project",
            },
            {
                "key": "task",
                "label": "执行第一次任务",
                "description": "生成计划、批准并让 Agent 修改代码、运行测试与审查",
                "done": completed_run,
                "action": "执行任务",
                "href": "/tasks",
            },
        ]
        # First-run means the user has not yet dismissed onboarding AND has not
        # completed a real code task run.
        needed = not dismissed and not completed_run
        return {
            "needed": needed,
            "dismissed": dismissed,
            "steps": steps,
            "project_count": len(projects),
            "completed_run": completed_run,
        }

    def complete_onboarding(self) -> dict[str, Any]:
        self.product.product_repository.save_product_setting(
            self.ONBOARDING_SETTING_KEY, "1", source="USER"
        )
        return {"status": "ok", "dismissed": True}

    def create_demo_project(self) -> dict[str, Any]:
        """Materialize the experience demo project into the user workspace and
        import it. This is what a downloaded user does for the '导入体验项目'
        step without needing the source repository.

        The demo is generated by AES with a fixed, known file set. It lives in
        the workspace directory (outside the AES data dir), so it can be audited
        normally. AES-generated projects are imported directly (bypassing the
        user-path validation that forbids importing AES data directories).
        """
        workspace = self.product.dirs.workspace
        workspace.mkdir(parents=True, exist_ok=True)
        demo_root = workspace / "experience-demo"

        existing = self.inspector_repo.get_project_by_path(str(demo_root))
        if existing is not None:
            # The demo already exists under this path: refresh its record and
            # return it (idempotent — a repeated click never duplicates it).
            return self.refresh_project(existing["project_id"])

        self._write_demo(demo_root)
        inspector = InspectorService(self.inspector_repo)
        result = inspector.inspect(str(demo_root))
        project_id = result["project_id"]
        self.inspector_repo.upsert_project(
            project_id,
            name=demo_root.name,
            root_ref=demo_root.name,
            root_path=str(demo_root),
        )
        return self.get_project(project_id)

    def start_demo_experience(self) -> dict[str, Any]:
        """One-click demo experience: create copy -> import -> validate path ->
        run Audit -> return the audit for review.

        This is what the '开始示例体验' button does, so a fresh user goes from
        zero to a reviewable Audit in one action.
        """
        project = self.create_demo_project()
        audit = self.create_audit(project["project_id"])
        return {
            "project": project,
            "audit": audit,
            "hint": "示例项目已创建、导入并通过路径校验；审计已完成，可进入审查。",
        }

    def _write_demo(self, root: Path) -> None:
        files: dict[str, str] = {
            "pyproject.toml": _DEMO_PYPROJECT,
            "src/aes_demo/__init__.py": _DEMO_INIT,
            "src/aes_demo/client.py": _DEMO_CLIENT,
            "tests/test_client.py": _DEMO_TEST,
            "README.md": _DEMO_README,
            "TASK.md": _DEMO_TASK,
        }
        for rel, content in files.items():
            target = root / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(content, encoding="utf-8")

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
