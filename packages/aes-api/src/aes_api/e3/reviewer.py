"""S13 Agent Governance: independent ReviewerService.

The Reviewer is a distinct governance component from the Coding Agent. It never
reuses the executing agent's self-reported status or message: it judges the
approved acceptance criteria against ACTUAL evidence — the diff, the objective
test exit code, and the files present in the working directory.

Each criterion gets one evidence item. The verdict is PASS only when every
criterion has evidence. This is what gates task completion; the Coding Agent
cannot decide its own completion.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

REVIEWER_IDENTITY = "aes-reviewer"  # distinct from any host's self-report


class ReviewFailure(Exception):
    def __init__(self, failed_criteria: list[dict[str, Any]]) -> None:
        super().__init__("acceptance criteria not met")
        self.failed_criteria = failed_criteria


def _contains_text(text: str, *needles: str) -> bool:
    lowered = text.lower()
    return any(needle.lower() in lowered for needle in needles)


class ReviewerService:
    """Independent, evidence-based acceptance reviewer (no model calls)."""

    def review(
        self,
        *,
        goal: str,
        acceptance_criteria: list[str],
        diff: str,
        changed_files: list[str],
        test_exit_code: int,
        test_command: str,
        working_directory: str,
        policy_violation: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Judge each acceptance criterion against concrete evidence.

        Returns:
            {
              "reviewer": "aes-reviewer",
              "status": "PASS" | "FAIL",
              "criteria": [{criterion, evidence, passed}],
              "failed": [...criterion texts...],
              "basis": "独立证据审查：Diff + 测试退出码 + 文件清单",
            }
        """
        root = Path(working_directory)
        criteria = list(acceptance_criteria or [])
        results: list[dict[str, Any]] = []
        passed_count = 0

        for criterion in criteria:
            passed, evidence = self._check(
                criterion=criterion,
                root=root,
                diff=diff,
                changed_files=changed_files,
                test_exit_code=test_exit_code,
                test_command=test_command,
            )
            if passed:
                passed_count += 1
            results.append(
                {"criterion": criterion, "passed": passed, "evidence": evidence}
            )

        # Governance guardrails are also evidence, independent of the agent.
        guardrails: list[dict[str, Any]] = [
            {
                "criterion": "测试命令真实退出码为 0",
                "passed": test_exit_code == 0,
                "evidence": f"exit code = {test_exit_code}（{test_command}）",
            },
            {
                "criterion": "无文件越界 / 策略违规",
                "passed": not policy_violation,
                "evidence": str(policy_violation or "无违规"),
            },
            {
                "criterion": "存在实际代码变更（Diff 非空）",
                "passed": bool(diff.strip()) or bool(changed_files),
                "evidence": f"{len(changed_files)} 个文件变更",
            },
        ]
        for guardrail in guardrails:
            if guardrail["passed"]:
                passed_count += 1
            results.append(guardrail)

        status = "PASS" if passed_count == len(results) else "FAIL"
        failed = [r["criterion"] for r in results if not r["passed"]]
        return {
            "reviewer": REVIEWER_IDENTITY,
            "status": status,
            "criteria": results,
            "failed": failed,
            "passed_count": passed_count,
            "total": len(results),
            "basis": "独立证据审查：Diff + 测试退出码 + 文件清单（不复用执行 Agent 自述）",
        }

    @staticmethod
    def _source_text(root: Path) -> str:
        """Combined text of the project's source files (actual evidence)."""
        parts: list[str] = []
        for path in sorted(root.rglob("*")):
            if not path.is_file():
                continue
            rel = path.relative_to(root).as_posix()
            if any(part in rel for part in (".git/", ".aes/", "__pycache__", "node_modules/", ".venv/")):
                continue
            if path.suffix not in (".py", ".ts", ".js", ".tsx", ".jsx", ".go", ".rs", ".java", ".sql", ".toml", ".yml", ".yaml", ".json", ".md"):
                continue
            try:
                parts.append(path.read_text(encoding="utf-8", errors="replace"))
            except OSError:
                continue
        return "\n".join(parts)

    # -------------------------------------------------------------- checks

    def _check(
        self,
        *,
        criterion: str,
        root: Path,
        diff: str,
        changed_files: list[str],
        test_exit_code: int,
        test_command: str,
    ) -> tuple[bool, str]:
        lowered = criterion.lower()
        if "测试" in criterion or "test" in lowered or "退出码" in criterion:
            return test_exit_code == 0, f"测试命令 {test_command} 退出码 = {test_exit_code}"
        if "readme" in lowered or "说明" in criterion:
            found = list(root.glob("README*"))
            return bool(found), f"README：{', '.join(p.name for p in found) or '未找到'}"
        if "docker" in lowered and ("file" in lowered or "compose" in lowered):
            dockerfile = (root / "Dockerfile").exists()
            compose = (root / "docker-compose.yml").exists() or (root / "docker-compose.yaml").exists()
            return dockerfile and compose, f"Dockerfile={dockerfile} compose={compose}"
        if "dockerfile" in lowered:
            found = (root / "Dockerfile").exists()
            return found, f"Dockerfile={found}"
        if "pyproject" in lowered or "依赖清单" in criterion:
            found = (root / "pyproject.toml").exists() or (root / "package.json").exists()
            return found, f"依赖清单存在={found}"
        if "入口" in criterion or "main" in lowered or "可编译" in criterion or "导入" in criterion:
            mains = [p for p in root.rglob("*") if p.is_file() and p.suffix in (".py", ".ts", ".js") and "main" in p.name]
            return bool(mains), f"入口文件：{', '.join(p.relative_to(root).as_posix() for p in mains[:3]) or '未找到'}"
        if "auth" in lowered or "jwt" in lowered or "注册" in criterion or "登录" in criterion:
            # Inspect the ACTUAL project source (accumulated across repair
            # rounds), not only this round's diff.
            source_text = self._source_text(root)
            evidence = (
                _contains_text(source_text, "jwt", "login", "register", "密码")
                or "注册" in source_text or "登录" in source_text
                or _contains_text(diff, "jwt", "login", "register")
            )
            return evidence, f"项目源码含 auth/jwt 实现={evidence}"
        if "database" in lowered or "数据" in criterion or "sqlalchemy" in lowered:
            source_text = self._source_text(root)
            evidence = (
                _contains_text(source_text, "sqlalchemy", "create_engine", "postgres", "psycopg")
                or _contains_text(diff, "sqlalchemy", "create_engine", "postgres", "psycopg")
            )
            return evidence, f"项目源码含数据访问层={evidence}"
        if "自动化测试" in criterion or "测试文件" in criterion:
            tests = [p for p in root.rglob("tests/*") if p.is_file() and p.suffix in (".py", ".js", ".ts")]
            return bool(tests), f"测试文件：{len(tests)} 个"
        # Fallback: the criterion mentions a path/file that must exist.
        path_hint = re.search(r"[A-Za-z_][A-Za-z0-9_./-]+", criterion)
        if path_hint:
            candidate = root / path_hint.group(0)
            if candidate.exists():
                return True, f"文件存在：{path_hint.group(0)}"
        # Default: the change must touch something for this criterion to hold.
        return bool(diff.strip()), "默认判定：存在代码变更"
