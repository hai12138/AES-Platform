"""S13 Reliable Delivery: independent evidence-based ReviewerService.

The Reviewer is a distinct governance component from the Coding Agent. It never
reuses the executing agent's self-reported status or message: it judges the
approved acceptance criteria against ACTUAL evidence — the diff, the objective
test exit code, the files present in the working directory and the workspace
snapshot.

Each criterion is bound to evidence and gets one verdict:

- PASS          evidence exists and satisfies the criterion
- FAIL          evidence exists but does NOT satisfy the criterion
- NO_EVIDENCE   no evidence could be produced (blocks completion)

The verdict is PASS only when every criterion PASSes and no criterion is
NO_EVIDENCE. This is what gates task completion; the Coding Agent cannot decide
its own completion. AES — not the agent — runs the objective tests and the
per-criterion evidence commands; the Reviewer judges those AES-produced results.

A structured criterion (dict) may carry:

    criterion          human-readable text
    required_command   command AES runs for evidence (e.g. python -m pytest ...)
    expected_exit_code expected exit code for that command (default 0)
    required_artifact  a file that must exist in the working directory
    evidence_source    aes_test_execution | aes_evidence_command | artifact
    review_rule        test_exit_zero | command_exit_zero | artifact_exists |
                       no_plaintext_secret | tests_not_weakened |
                       source_contains | tests_cover | readme_consistent
    keywords           comma-separated tokens for source_contains / tests_cover

Plain string criteria (backward compatible) fall back to keyword heuristics.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

REVIEWER_IDENTITY = "aes-reviewer"  # distinct from any host's self-report

_IGNORED_DIRS = {".git", ".aes", ".venv", "venv", "node_modules", "__pycache__",
                 ".pytest_cache", "dist", "build", ".mypy_cache", ".ruff_cache"}
_SOURCE_SUFFIXES = {".py", ".ts", ".js", ".tsx", ".jsx", ".go", ".rs", ".java",
                    ".sql", ".toml", ".yml", ".yaml", ".json", ".md", ".cfg", ".ini", ".env.example"}

# Placeholder / obviously-not-a-secret values excluded from the plaintext scan.
_PLACEHOLDER_SECRETS = {
    "change-me", "changeme", "change_me", "your-secret", "your_secret", "your-key",
    "your_key", "your-token", "your_token", "your-api-key", "your_api_key",
    "replace-me", "replace_me", "placeholder", "example", "demo", "dummy",
    "secret", "password", "secret-key", "secret_key", "xxx", "xxxxx", "test",
    "test-pass", "testpass", "test_password", "default-secret", "default_secret",
    "set-me", "set_me", "insecure", "tbd", "<your-secret>", "changeme123",
    "dev-only-insecure-secret", "dev-only", "dev-secret", "dev_secret",
    "development-secret", "insecure-secret", "insecure-secret-key", "not-a-secret",
    "example-secret", "example_key", "sample-secret", "sample_secret", "temp-secret",
}
# Markers that indicate a value is a runtime generation instruction or a
# documented placeholder, NOT a literal secret.
_SECRET_GENERATION_MARKERS = ("$(", "python -c", "openssl", "secrets.", "token_hex",
                              "uuid", "random.", "placeholder", "insecure", "dev-only",
                              "your-", "your_", "replace", "generate", "example", "sample")


class ReviewFailure(Exception):
    def __init__(self, failed_criteria: list[dict[str, Any]]) -> None:
        super().__init__("acceptance criteria not met")
        self.failed_criteria = failed_criteria


def _contains_text(text: str, *needles: str) -> bool:
    lowered = text.lower()
    return any(needle.lower() in lowered for needle in needles)


def _display_text(raw: str | dict[str, Any]) -> str:
    if isinstance(raw, dict):
        return str(raw.get("criterion") or raw.get("text") or "").strip()
    return str(raw).strip()


@dataclass
class ReviewContext:
    root: Path
    diff: str = ""
    changed_files: list[str] = field(default_factory=list)
    test_results: list[dict[str, Any]] = field(default_factory=list)
    test_command: str = ""
    policy_violation: dict[str, Any] | None = None
    boundary_scan: dict[str, Any] | None = None

    def primary(self) -> dict[str, Any] | None:
        for result in self.test_results:
            if result.get("kind") == "primary":
                return result
        if self.test_results:
            return self.test_results[0]
        return None

    def command_result(self, command: str) -> dict[str, Any] | None:
        target = command.strip()
        for result in self.test_results:
            if (result.get("command") or "").strip() == target:
                return result
        return None


class ReviewerService:
    """Independent, evidence-based acceptance reviewer (no model calls)."""

    def review(
        self,
        *,
        goal: str,
        acceptance_criteria: list[Any],
        diff: str,
        changed_files: list[str],
        test_exit_code: int | None = None,
        test_command: str = "",
        working_directory: str,
        policy_violation: dict[str, Any] | None = None,
        test_results: list[dict[str, Any]] | None = None,
        boundary_scan: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Judge each acceptance criterion against concrete evidence.

        Args:
            acceptance_criteria: list of plain strings or evidence-bound dicts.
            test_exit_code: kept for backward compatibility; test_results
                (AES's independent execution record) is authoritative when given.
            test_results: AES-run objective test records (primary + evidence).
            boundary_scan: {"outside_writes": [...]} from the AES boundary scan.

        Returns:
            {
              "reviewer": "aes-reviewer",
              "status": "PASS" | "FAIL",
              "criteria": [{criterion, verdict, passed, evidence}],
              "failed": [...texts...],
              "basis": "...",
            }
        """
        ctx = ReviewContext(
            root=Path(working_directory),
            diff=diff or "",
            changed_files=list(changed_files or []),
            test_results=list(test_results or []),
            test_command=test_command or "",
            policy_violation=policy_violation,
            boundary_scan=boundary_scan,
        )
        # Backward compatibility: build a primary record when the caller only
        # passed the exit code (older callers / direct tests).
        if not ctx.test_results and test_exit_code is not None:
            ctx.test_results = [
                {"command": test_command, "exit_code": test_exit_code, "passed": 0,
                 "failed": 0, "skipped": 0, "kind": "primary"}
            ]

        criteria = list(acceptance_criteria or [])
        results: list[dict[str, Any]] = []
        for raw in criteria:
            verdict, evidence = self._check_criterion(raw, ctx)
            results.append(
                {
                    "criterion": _display_text(raw),
                    "verdict": verdict,
                    "passed": verdict == "PASS",
                    "evidence": evidence,
                }
            )

        guardrails = self._guardrails(ctx, results)
        for guardrail in guardrails:
            results.append(guardrail)

        missing = [r["criterion"] for r in results if r["verdict"] == "NO_EVIDENCE"]
        passed_count = sum(1 for r in results if r["passed"])
        status = "PASS" if passed_count == len(results) and not missing else "FAIL"
        failed = [r["criterion"] for r in results if not r["passed"]]
        return {
            "reviewer": REVIEWER_IDENTITY,
            "status": status,
            "criteria": results,
            "failed": failed,
            "passed_count": passed_count,
            "total": len(results),
            "basis": "独立证据审查：Diff + AES 独立测试执行 + 文件清单 + 工作区快照（不复用执行 Agent 自述）",
        }

    # ------------------------------------------------------------ guardrails

    def _guardrails(self, ctx: ReviewContext, criteria: list[dict[str, Any]]) -> list[dict[str, Any]]:
        primary = ctx.primary()
        exit_ok = bool(primary and primary.get("exit_code") == 0 and not primary.get("timed_out"))
        exit_text = (
            f"exit code = {primary.get('exit_code')}"
            + ("（超时）" if primary.get("timed_out") else "")
            + f"（{primary.get('command') or ctx.test_command}）"
            if primary else "缺少测试执行记录"
        )
        weakening = self._detect_test_weakening(ctx.diff, ctx.changed_files)
        no_missing = not any(c["verdict"] == "NO_EVIDENCE" for c in criteria)
        outside = (ctx.boundary_scan or {}).get("outside_writes") or []
        # A repair/continuation round may legitimately have an empty diff when
        # the work was already completed in an earlier round and this round only
        # verified it. Real work is still proven when every acceptance criterion
        # carries evidence (source files, pytest exit 0, artifacts) — so the
        # "real change" guardrail accepts EITHER a non-empty diff OR all-bound
        # acceptance criteria passing.
        has_diff = bool(ctx.diff.strip()) or bool(ctx.changed_files)
        acceptance_ok = bool(criteria) and all(c.get("passed") for c in criteria)
        guardrails: list[dict[str, Any]] = [
            {
                "criterion": "测试命令真实退出码为 0（AES 独立执行）",
                "verdict": "PASS" if exit_ok else "FAIL",
                "passed": exit_ok,
                "evidence": exit_text,
            },
            {
                "criterion": "无文件越界 / 策略违规",
                "verdict": "PASS" if not ctx.policy_violation else "FAIL",
                "passed": not ctx.policy_violation,
                "evidence": str(ctx.policy_violation or "无违规"),
            },
            {
                "criterion": "存在实际代码变更（Diff 非空或验收标准均有证据）",
                "verdict": "PASS" if has_diff or acceptance_ok else "FAIL",
                "passed": has_diff or acceptance_ok,
                "evidence": (
                    f"{len(ctx.changed_files)} 个文件变更"
                    if has_diff
                    else "验收标准全部有证据（含前序轮次创建的实际代码）"
                ),
            },
            {
                "criterion": "测试未被删除 / 跳过 / 弱化",
                "verdict": "PASS" if not weakening else "FAIL",
                "passed": not weakening,
                "evidence": "未发现测试弱化" if not weakening else "; ".join(weakening[:5]),
            },
            {
                "criterion": "无缺失证据（无 NO_EVIDENCE）",
                "verdict": "PASS" if no_missing else "FAIL",
                "passed": no_missing,
                "evidence": "全部验收标准均有证据" if no_missing else "存在 NO_EVIDENCE 验收项，禁止完成",
            },
            {
                "criterion": "项目目录外无新增修改",
                "verdict": "PASS" if not outside else "FAIL",
                "passed": not outside,
                "evidence": "工作区边界扫描未发现越界写入" if not outside else f"越界写入：{', '.join(outside[:5])}",
            },
        ]
        return guardrails

    # ------------------------------------------------------------- criterion

    def _check_criterion(self, raw: str | dict[str, Any], ctx: ReviewContext) -> tuple[str, str]:
        if isinstance(raw, str):
            return self._legacy_check(raw, ctx)
        text = _display_text(raw)
        rule = str(raw.get("review_rule") or "default").strip()
        artifact = str(raw.get("required_artifact") or "").strip()
        command = str(raw.get("required_command") or "").strip()
        expected = raw.get("expected_exit_code")
        keywords = [kw.strip() for kw in str(raw.get("keywords") or "").split(",") if kw.strip()]

        # Universal artifact existence: a bound artifact that does not exist is
        # NO_EVIDENCE (there is nothing to review), which blocks completion.
        artifact_found = True
        if artifact and not (ctx.root / artifact).exists():
            return "NO_EVIDENCE", f"缺少必需产物：{artifact}（验收标准已绑定该产物）"
        artifact_text = f"产物存在：{artifact}; " if artifact else ""

        # Resolve the bound command result when one is declared.
        cmd_result = ctx.command_result(command) if command else None
        if command and cmd_result is None:
            return "NO_EVIDENCE", f"缺少命令证据：{command}（AES 未执行该证据命令）"

        if rule == "test_exit_zero":
            return self._rule_test_exit_zero(ctx)
        if rule == "command_exit_zero":
            return self._rule_command_exit_zero(command, cmd_result, expected)
        if rule == "artifact_exists":
            return "PASS", artifact_text or f"产物存在：{artifact}"
        if rule == "no_plaintext_secret":
            findings = self._scan_plaintext_secrets(ctx.root)
            if findings:
                return "FAIL", f"发现疑似明文 Secret：{'、'.join(findings[:6])}"
            return "PASS", "未发现明文 Secret（源码扫描）"
        if rule == "tests_not_weakened":
            findings = self._detect_test_weakening(ctx.diff, ctx.changed_files)
            if findings:
                return "FAIL", "; ".join(findings[:6])
            return "PASS", "未发现测试被删除/跳过/弱化"
        if rule == "source_contains":
            missing = self._source_missing_keywords(ctx, keywords)
            if missing:
                return "FAIL", f"源码缺少关键词：{', '.join(missing)}"
            return "PASS", f"源码包含：{', '.join(keywords)}"
        if rule == "tests_cover":
            uncovered = self._behaviors_uncovered(ctx, keywords)
            if uncovered:
                return "FAIL", f"功能测试未覆盖：{', '.join(uncovered)}"
            return "PASS", f"功能测试覆盖：{', '.join(keywords)}"
        if rule == "readme_consistent":
            return self._rule_readme_consistent(ctx)
        # default: the bound command must have exited as expected.
        if command:
            return self._rule_command_exit_zero(command, cmd_result, expected)
        # No rule and no command: judge the free text with heuristics.
        return self._legacy_check(text, ctx)

    # ---------------------------------------------------------------- rules

    @staticmethod
    def _rule_test_exit_zero(ctx: ReviewContext) -> tuple[str, str]:
        primary = ctx.primary()
        if primary is None:
            return "NO_EVIDENCE", "缺少测试执行记录（AES 未独立执行测试）"
        ok = primary.get("exit_code") == 0 and not primary.get("timed_out")
        cmd = primary.get("command") or ctx.test_command
        detail = (
            f"{cmd} 退出码={primary.get('exit_code')} 通过={primary.get('passed', 0)} "
            f"失败={primary.get('failed', 0)} 跳过={primary.get('skipped', 0)}"
        )
        return ("PASS" if ok else "FAIL"), detail

    @staticmethod
    def _rule_command_exit_zero(
        command: str, result: dict[str, Any] | None, expected: Any
    ) -> tuple[str, str]:
        if result is None:
            return "NO_EVIDENCE", f"缺少命令证据：{command}"
        want = int(expected) if expected is not None else 0
        ok = result.get("exit_code") == want and not result.get("timed_out")
        return ("PASS" if ok else "FAIL"), f"{command} 退出码={result.get('exit_code')}（期望 {want}）"

    @staticmethod
    def _rule_readme_consistent(ctx: ReviewContext) -> tuple[str, str]:
        readmes = [p for p in ctx.root.rglob("README*") if p.is_file()]
        if not readmes:
            return "FAIL", "缺少 README"
        text = "\n".join(p.read_text(encoding="utf-8", errors="replace") for p in readmes)
        # Extract a uvicorn / python -m / node startup command from the README.
        uvicorn_matches = re.findall(r"uvicorn\s+([\w.]+):(\w+)", text)
        for module, attr in uvicorn_matches:
            candidates = [
                ctx.root / f"{module.replace('.', '/')}.py",
                ctx.root / "src" / f"{module.replace('.', '/')}.py",
            ]
            if any(c.exists() for c in candidates):
                return "PASS", f"README 启动命令 {module}:{attr} 与项目入口一致"
            return "FAIL", f"README 启动命令 {module}:{attr} 与项目入口不一致"
        if _contains_text(text, "docker", "compose up"):
            return "PASS", "README 以 Docker 方式说明启动"
        return "FAIL", "README 未说明与项目一致的启动方式"

    # --------------------------------------------------------------- legacy

    def _legacy_check(self, criterion: str, ctx: ReviewContext) -> tuple[str, str]:
        lowered = criterion.lower()
        root = ctx.root
        if "测试" in criterion or "test" in lowered or "退出码" in criterion:
            primary = ctx.primary()
            if primary is None:
                return "FAIL", "缺少测试执行记录"
            ok = primary.get("exit_code") == 0 and not primary.get("timed_out")
            return ("PASS" if ok else "FAIL"), f"测试命令 {primary.get('command') or ctx.test_command} 退出码 = {primary.get('exit_code')}"
        if "readme" in lowered or "说明" in criterion:
            found = list(root.glob("README*"))
            if found:
                return "PASS", f"README：{', '.join(p.name for p in found)}"
            return "FAIL", "未找到 README"
        if "docker" in lowered and ("file" in lowered or "compose" in lowered):
            dockerfile = (root / "Dockerfile").exists()
            compose = (root / "docker-compose.yml").exists() or (root / "docker-compose.yaml").exists()
            ok = dockerfile and compose
            return ("PASS" if ok else "FAIL"), f"Dockerfile={dockerfile} compose={compose}"
        if "dockerfile" in lowered:
            found = (root / "Dockerfile").exists()
            return ("PASS" if found else "FAIL"), f"Dockerfile={found}"
        if "pyproject" in lowered or "依赖清单" in criterion:
            found = (root / "pyproject.toml").exists() or (root / "package.json").exists()
            return ("PASS" if found else "FAIL"), f"依赖清单存在={found}"
        if "入口" in criterion or "main" in lowered or "可编译" in criterion or "导入" in criterion:
            mains = [p for p in root.rglob("*") if p.is_file() and p.suffix in (".py", ".ts", ".js") and "main" in p.name]
            found = bool(mains)
            return ("PASS" if found else "FAIL"), f"入口文件：{', '.join(p.relative_to(root).as_posix() for p in mains[:3]) or '未找到'}"
        if "auth" in lowered or "jwt" in lowered or "注册" in criterion or "登录" in criterion:
            source_text = self._source_text(root)
            evidence = (
                _contains_text(source_text, "jwt", "login", "register", "密码")
                or "注册" in source_text or "登录" in source_text
                or _contains_text(ctx.diff, "jwt", "login", "register")
            )
            return ("PASS" if evidence else "FAIL"), f"项目源码含 auth/jwt 实现={evidence}"
        if "database" in lowered or "数据" in criterion or "sqlalchemy" in lowered:
            source_text = self._source_text(root)
            evidence = (
                _contains_text(source_text, "sqlalchemy", "create_engine", "postgres", "psycopg")
                or _contains_text(ctx.diff, "sqlalchemy", "create_engine", "postgres", "psycopg")
            )
            return ("PASS" if evidence else "FAIL"), f"项目源码含数据访问层={evidence}"
        if "自动化测试" in criterion or "测试文件" in criterion:
            tests = [p for p in root.rglob("tests/*") if p.is_file() and p.suffix in (".py", ".js", ".ts")]
            found = bool(tests)
            return ("PASS" if found else "FAIL"), f"测试文件：{len(tests)} 个"
        # Fallback: the criterion mentions a path/file that must exist.
        path_hint = re.search(r"[A-Za-z_][A-Za-z0-9_./-]+", criterion)
        if path_hint:
            candidate = root / path_hint.group(0)
            if candidate.exists():
                return "PASS", f"文件存在：{path_hint.group(0)}"
        return ("PASS" if ctx.diff.strip() else "FAIL"), "默认判定：存在代码变更"

    # --------------------------------------------------------------- helpers

    @staticmethod
    def _source_text(root: Path) -> str:
        parts: list[str] = []
        for path in sorted(root.rglob("*")):
            if not path.is_file():
                continue
            rel = path.relative_to(root).as_posix()
            if any(part in rel for part in _IGNORED_DIRS):
                continue
            if path.suffix not in _SOURCE_SUFFIXES:
                continue
            try:
                parts.append(path.read_text(encoding="utf-8", errors="replace"))
            except OSError:
                continue
        return "\n".join(parts)

    def _source_missing_keywords(self, ctx: ReviewContext, keywords: list[str]) -> list[str]:
        if not keywords:
            return []
        source_text = self._source_text(ctx.root)
        return [kw for kw in keywords if kw not in source_text and kw not in ctx.diff]

    # -------------------------------------------- behavior coverage (tests)

    _BEHAVIOR_TOKENS: dict[str, tuple[str, ...]] = {
        "health": ("/health", "health"),
        "register": ("register", "signup", "注册"),
        "duplicate": ("duplicate", "already", "exists", "409", "400", "重复"),
        "login": ("login", "登录"),
        "jwt": ("jwt", "token", "access_token"),
        "401": ("401", "unauthorized", "forbidden"),
        "wrong_password": ("wrong", "incorrect", "401", "密码错误"),
        "protected": ("/me", "protected", "current_user", "me"),
        "password_hash": ("password_hash", "hash", "pbkdf2", "sha256"),
        "sqlalchemy": ("sqlalchemy", "create_engine", "session"),
    }

    def _behaviors_uncovered(self, ctx: ReviewContext, keywords: list[str]) -> list[str]:
        test_text = ""
        tests_dir = ctx.root / "tests"
        for path in sorted(tests_dir.rglob("*")):
            if path.is_file() and path.suffix in (".py", ".js", ".ts"):
                try:
                    test_text += "\n" + path.read_text(encoding="utf-8", errors="replace")
                except OSError:
                    continue
        uncovered: list[str] = []
        for kw in keywords:
            key = kw.strip().lower()
            tokens = self._BEHAVIOR_TOKENS.get(key, (key,))
            if not any(tok in test_text for tok in tokens):
                uncovered.append(kw)
        return uncovered

    # ------------------------------------------------ test weakening (diff)

    def _detect_test_weakening(self, diff: str, changed_files: list[str]) -> list[str]:
        """Detect net test weakening (removing tests/asserts or adding skips).

        Uses per-file net accounting so a rewrite that REPLACES a test with an
        equally strong one (removed 1 def + added 1 def) is NOT flagged, while a
        genuine deletion/skip/assert-dropping IS.
        """
        findings: list[str] = []
        removed_files: list[str] = []
        stats: dict[str, dict[str, int]] = {}
        pending: str | None = None
        current = ""
        for line in (diff or "").splitlines():
            if line.startswith("--- a/"):
                old = line[6:].strip()
                if old != "/dev/null":
                    pending = old
                continue
            if line.startswith("+++ b/"):
                new = line[6:].strip()
                if pending and pending.startswith("tests/") and new == "/dev/null":
                    removed_files.append(pending)
                current = pending if (pending or "").startswith("tests/") else ""
                pending = None
                continue
            if not current:
                continue
            entry = stats.setdefault(
                current, {"rm_defs": 0, "add_defs": 0, "rm_asserts": 0, "add_asserts": 0, "add_skips": 0}
            )
            stripped = line[1:].strip() if len(line) > 1 else ""
            if line.startswith("-"):
                if re.search(r"\bdef\s+test_", stripped):
                    entry["rm_defs"] += 1
                elif "assert" in stripped:
                    entry["rm_asserts"] += 1
            elif line.startswith("+"):
                if re.search(r"\bdef\s+test_", stripped):
                    entry["add_defs"] += 1
                elif "assert" in stripped:
                    entry["add_asserts"] += 1
                elif (
                    "@pytest.mark.skip" in stripped
                    or "@pytest.mark.skipif" in stripped
                    or "pytest.skip(" in stripped
                    or "@unittest.skip" in stripped
                ):
                    entry["add_skips"] += 1
        if removed_files:
            findings.append("删除测试文件：" + ", ".join(removed_files))
        for path, s in stats.items():
            if s["rm_defs"] > s["add_defs"]:
                findings.append(f"{path}：测试函数减少 {s['rm_defs'] - s['add_defs']} 个")
            if s["rm_asserts"] > s["add_asserts"]:
                findings.append(f"{path}：断言减少 {s['rm_asserts'] - s['add_asserts']} 个")
            if s["add_skips"] > 0:
                findings.append(f"{path}：新增跳过标记 {s['add_skips']} 处")
        return findings

    # --------------------------------------------- plaintext secret scan

    _SECRET_PATTERNS = [
        re.compile(r"(?i)\b(secret[_-]?key|jwt[_-]?secret|api[_-]?key|apikey|access[_-]?token"
                   r"|refresh[_-]?token|db[_-]?password|dbpassword|passwd|client[_-]?secret)"
                   r"\s*[:=]\s*[\"'][^\"']{6,}[\"']"),
        re.compile(r"(?i)\b(password)(?!_hash|_salt|_pepper)\s*[:=]\s*[\"'][^\"']{6,}[\"']"),
    ]

    def _scan_plaintext_secrets(self, root: Path) -> list[str]:
        findings: list[str] = []
        for path in sorted(root.rglob("*")):
            if not path.is_file():
                continue
            rel = path.relative_to(root).as_posix()
            if any(part in rel for part in _IGNORED_DIRS):
                continue
            if path.suffix not in _SOURCE_SUFFIXES:
                continue
            # Test fixtures use dummy passwords; they are not real secrets.
            if rel.startswith("tests/"):
                continue
            try:
                text = path.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
            for pattern in self._SECRET_PATTERNS:
                for match in pattern.finditer(text):
                    value = match.group(1).lower()
                    # Extract the literal value (last quoted group).
                    quoted = re.findall(r"[\"']([^\"']+)[\"']", match.group(0))
                    literal = (quoted[-1] if quoted else "").lower().strip()
                    if literal in _PLACEHOLDER_SECRETS:
                        continue
                    # Runtime generation instructions (SECRET_KEY="$(python -c
                    # 'secrets.token_hex...')") and documented placeholders are
                    # not plaintext leaks — skip them.
                    match_text = match.group(0).lower()
                    if any(marker in match_text or marker in literal for marker in _SECRET_GENERATION_MARKERS):
                        continue
                    findings.append(f"{rel}: {match.group(0)[:60]}")
                    break
        return findings
