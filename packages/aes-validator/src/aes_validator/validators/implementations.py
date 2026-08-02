"""First-batch static validators for the S6 seeded rules."""

from __future__ import annotations

import re
from typing import Any

from aes_validator.model.enums import FindingStatus, Severity
from aes_validator.validators.base import (
    StaticValidator,
    ValidatorContext,
    ValidatorOutcome,
)
from aes_validator.util import find_secrets


def _code_files(files: dict[str, str]) -> list[str]:
    return [
        rel
        for rel in files
        if rel.endswith((".py", ".js", ".ts", ".jsx", ".tsx", ".go", ".java", ".sh"))
    ]


def _line_of(text: str, pattern: str) -> int | None:
    try:
        regex = re.compile(pattern, re.IGNORECASE)
    except re.error:
        return None
    for line_no, line in enumerate(text.splitlines(), start=1):
        if regex.search(line):
            return line_no
    return None


class ProjectBasicsValidator(StaticValidator):
    validator_id = "project-basics"
    supported_rule_ids = ["AES-100-001"]
    supported_capabilities = ["project-config"]
    supported_languages = []
    verification_types = ["STATIC"]

    def validate(self, context: ValidatorContext) -> ValidatorOutcome:
        rule = context.rule
        evidence = context.evidence
        rels = set(context.files)
        has_git = ".git" in rels or any(".git/" in rel for rel in rels)
        has_config = any(
            rel in rels
            for rel in ("pyproject.toml", "package.json", "setup.cfg", "config.yaml", ".aes/project.yaml")
        )
        has_backup = any(
            rel.endswith((".bak", ".backup", ".orig")) or "backup" in rel
            for rel in rels
        )
        has_env_example = any(".env.example" in rel for rel in rels)
        if has_config:
            if has_git or has_backup:
                return ValidatorOutcome(
                    status=FindingStatus.PASS,
                    severity=Severity.INFO,
                    confidence=0.9,
                    message="配置存在于版本控制或备份机制中",
                    file=next((rel for rel in rels if ".aes/project.yaml" in rel or rel == "pyproject.toml"), ""),
                    evidence=[
                        evidence.file_exists(
                            file=".git" if has_git else "backup",
                            exists=True,
                            project_id=context.project_id,
                        )
                    ],
                )
            return ValidatorOutcome(
                status=FindingStatus.FAIL,
                severity=Severity.HIGH,
                confidence=0.8,
                message="项目配置文件未纳入版本控制且无备份机制",
                file=next(iter(rels), ""),
                evidence=[
                    evidence.file_exists(file=".git", exists=False, project_id=context.project_id)
                ],
            )
        return ValidatorOutcome(
            status=FindingStatus.PASS,
            severity=Severity.INFO,
            confidence=0.7,
            message="未发现需要备份的项目配置",
            evidence=[
                evidence.file_exists(
                    file="pyproject.toml/package.json", exists=False, project_id=context.project_id
                )
            ],
        )


class AgentLoopValidator(StaticValidator):
    validator_id = "agent-loop"
    supported_rule_ids = ["AES-200-001"]
    supported_capabilities = ["agent-loop"]
    supported_languages = ["python", "javascript", "typescript"]
    verification_types = ["STATIC"]

    LOOP_RE = re.compile(r"\bwhile\s+True\b|\bwhile\s*\(?\s*True\s*\)?\s*:")
    TERMINATION_SIGNALS = (
        "break",
        "max_steps",
        "max_steps=",
        "max_iterations",
        "max_turns",
        "timeout",
        "terminate",
        "termination",
        "is_done",
        "done =",
        "stop",
        "return",
    )

    def validate(self, context: ValidatorContext) -> ValidatorOutcome:
        evidence = context.evidence
        code = _code_files(context.files)
        infinite_loops: list[str] = []
        terminated_loops: list[str] = []
        for rel in code:
            text = context.files[rel]
            if self.LOOP_RE.search(text):
                if any(signal in text for signal in self.TERMINATION_SIGNALS):
                    terminated_loops.append(rel)
                else:
                    infinite_loops.append(rel)
        if not code:
            return ValidatorOutcome(
                status=FindingStatus.NOT_CHECKED,
                severity=Severity.INFO,
                confidence=0.5,
                message="无源代码文件，无法静态检查 Agent 循环",
            )
        if infinite_loops:
            first = infinite_loops[0]
            line = _line_of(context.files[first], r"while\s+True")
            return ValidatorOutcome(
                status=FindingStatus.FAIL,
                severity=Severity.CRITICAL,
                confidence=0.85,
                message=f"发现无限循环且无法确认终止条件: {', '.join(infinite_loops[:5])}",
                file=first,
                start_line=line,
                evidence=[
                    evidence.text_match(
                        file=first,
                        text=context.files[first].splitlines()[line - 1] if line else "",
                        pattern="while True",
                        line=line or 1,
                        project_id=context.project_id,
                    )
                ],
            )
        if terminated_loops:
            return ValidatorOutcome(
                status=FindingStatus.PASS,
                severity=Severity.INFO,
                confidence=0.85,
                message="所有 Agent 循环包含终止条件信号",
                file=terminated_loops[0],
            )
        return ValidatorOutcome(
            status=FindingStatus.PASS,
            severity=Severity.INFO,
            confidence=0.7,
            message="未发现显式 Agent 主循环",
        )


class KnowledgeValidator(StaticValidator):
    validator_id = "knowledge"
    supported_rule_ids = ["AES-400-001"]
    supported_capabilities = ["knowledge", "rag"]
    supported_languages = []
    verification_types = ["STATIC"]

    KNOWLEDGE_FILES = ("knowledge", "atoms", "kb", "knowledge_base")
    SOURCE_SIGNALS = ("source", "citation", "reference", "来源", "引用", "provenance")

    def validate(self, context: ValidatorContext) -> ValidatorOutcome:
        evidence = context.evidence
        knowledge_files = [
            rel
            for rel in context.files
            if any(prefix in rel for prefix in self.KNOWLEDGE_FILES)
            or rel.endswith(("knowledge.yaml", "knowledge.json", "atoms.yaml"))
        ]
        if not knowledge_files:
            return ValidatorOutcome(
                status=FindingStatus.PASS,
                severity=Severity.INFO,
                confidence=0.7,
                message="未发现正式知识条目文件",
            )
        missing: list[str] = []
        for rel in knowledge_files:
            text = context.files[rel].lower()
            if not any(signal in text for signal in self.SOURCE_SIGNALS):
                missing.append(rel)
        if missing:
            return ValidatorOutcome(
                status=FindingStatus.FAIL,
                severity=Severity.HIGH,
                confidence=0.8,
                message=f"知识条目缺少来源引用: {', '.join(missing[:5])}",
                file=missing[0],
                evidence=[
                    evidence.file_exists(file=missing[0], exists=True, project_id=context.project_id)
                ],
            )
        return ValidatorOutcome(
            status=FindingStatus.PASS,
            severity=Severity.INFO,
            confidence=0.85,
            message="全部知识条目包含来源引用信号",
            file=knowledge_files[0],
        )


class ToolValidator(StaticValidator):
    validator_id = "tool-engineering"
    supported_rule_ids = ["AES-500-001"]
    supported_capabilities = ["tool", "mcp", "http"]
    supported_languages = ["python", "javascript", "typescript"]
    verification_types = ["STATIC"]

    CALL_RE = re.compile(
        r"requests\.(get|post|put|delete|patch)|httpx\.(get|post|put|delete|patch)|"
        r"aiohttp|urllib\.request|fetch\(|client\.chat\.completions|tool_call|call_tool",
        re.IGNORECASE,
    )
    TIMEOUT_RE = re.compile(r"timeout\s*=|timeout_seconds|['\"]timeout['\"]\s*:|RequestOptions", re.IGNORECASE)
    SCHEMA_RE = re.compile(r"input_schema|json_schema|BaseModel|pydantic|schema\s*=|structured_output", re.IGNORECASE)

    def validate(self, context: ValidatorContext) -> ValidatorOutcome:
        evidence = context.evidence
        code = _code_files(context.files)
        no_timeout: list[str] = []
        with_timeout: list[str] = []
        schema_missing: list[str] = []
        for rel in code:
            text = context.files[rel]
            has_call = self.CALL_RE.search(text)
            if not has_call:
                continue
            if self.TIMEOUT_RE.search(text):
                with_timeout.append(rel)
            else:
                no_timeout.append(rel)
            if "def tool" in text or "tool" in rel:
                if not self.SCHEMA_RE.search(text):
                    schema_missing.append(rel)
        if no_timeout:
            first = no_timeout[0]
            line = _line_of(context.files[first], self.CALL_RE.pattern)
            return ValidatorOutcome(
                status=FindingStatus.FAIL,
                severity=Severity.CRITICAL,
                confidence=0.85,
                message=f"外部工具/HTTP 调用未声明超时: {', '.join(no_timeout[:5])}",
                file=first,
                start_line=line,
                evidence=[
                    evidence.text_match(
                        file=first,
                        text=context.files[first].splitlines()[line - 1] if line else "",
                        pattern="external call",
                        line=line or 1,
                        project_id=context.project_id,
                    )
                ],
            )
        if schema_missing:
            return ValidatorOutcome(
                status=FindingStatus.WARNING,
                severity=Severity.MEDIUM,
                confidence=0.6,
                message=f"工具定义缺少输入 Schema/结构化校验: {', '.join(schema_missing[:5])}",
                file=schema_missing[0],
            )
        if with_timeout:
            return ValidatorOutcome(
                status=FindingStatus.PASS,
                severity=Severity.INFO,
                confidence=0.85,
                message="外部工具调用均声明超时",
                file=with_timeout[0],
            )
        return ValidatorOutcome(
            status=FindingStatus.PASS,
            severity=Severity.INFO,
            confidence=0.7,
            message="未发现外部工具/HTTP 调用",
        )


class SecurityValidator(StaticValidator):
    validator_id = "security-controls"
    supported_rule_ids = ["AES-600-001"]
    supported_capabilities = ["security", "tool", "mcp"]
    supported_languages = ["python", "javascript", "typescript", "shell"]
    verification_types = ["STATIC"]

    WRITE_RE = re.compile(
        r"os\.remove|shutil\.rmtree|unlink\(|open\([^)]*['\"]w['\"]|"
        r"subprocess\.run|subprocess\.call|Popen\(|git push|rm -rf|fs\.unlink|fs\.rm|"
        r"\.write\(",
        re.IGNORECASE,
    )
    APPROVAL_RE = re.compile(
        r"approve|approval|confirm|requires_confirmation|authorize|authorization|"
        r"has_permission|require_role|审批|授权|确认",
        re.IGNORECASE,
    )
    SHELL_RE = re.compile(r"shell\s*=\s*True|shell\s*=\s*1|exec\(|eval\(|os\.system\(", re.IGNORECASE)

    def validate(self, context: ValidatorContext) -> ValidatorOutcome:
        evidence = context.evidence
        code = _code_files(context.files)
        dangerous: list[tuple[str, int | None, str]] = []
        for rel in code:
            text = context.files[rel]
            write_line = _line_of(text, self.WRITE_RE.pattern)
            if write_line is not None:
                if self.APPROVAL_RE.search(text):
                    continue
                dangerous.append((rel, write_line, "write-without-approval"))
            shell_line = _line_of(text, self.SHELL_RE.pattern)
            if shell_line is not None:
                dangerous.append((rel, shell_line, "shell-command-execution"))
        # Secret exposure in tracked files.
        for rel, text in sorted(context.files.items()):
            if rel.startswith(".env.example") or "example" in rel:
                continue
            hits = find_secrets(text, limit=3)
            if hits:
                line_no, kind, _redacted = hits[0]
                dangerous.append((rel, line_no, f"secret-exposure:{kind}"))
        if dangerous:
            first, line, kind = dangerous[0]
            return ValidatorOutcome(
                status=FindingStatus.FAIL,
                severity=Severity.CRITICAL if kind.startswith("secret") else Severity.HIGH,
                confidence=0.8,
                message=f"危险操作缺少授权/安全控制 ({kind}): {', '.join(f'{rel}:{ln}' for rel, ln, _k in dangerous[:6])}",
                file=first,
                start_line=line,
                evidence=[
                    evidence.text_match(
                        file=first,
                        text=context.files.get(first, "").splitlines()[line - 1] if line else "",
                        pattern=kind,
                        line=line or 1,
                        project_id=context.project_id,
                    )
                ],
            )
        env_files = [rel for rel in context.files if rel == ".env" or rel.startswith(".env.") and "example" not in rel]
        if env_files:
            return ValidatorOutcome(
                status=FindingStatus.WARNING,
                severity=Severity.HIGH,
                confidence=0.7,
                message=f"环境变量文件被纳入项目扫描范围: {env_files}",
                file=env_files[0],
            )
        return ValidatorOutcome(
            status=FindingStatus.PASS,
            severity=Severity.INFO,
            confidence=0.85,
            message="未发现缺少授权/安全控制的危险操作",
        )


class GovernanceValidator(StaticValidator):
    validator_id = "governance"
    supported_rule_ids = ["AES-600-002"]
    supported_capabilities = ["governance"]
    supported_languages = []
    verification_types = ["STATIC"]

    def validate(self, context: ValidatorContext) -> ValidatorOutcome:
        governance_files = [
            rel
            for rel in context.files
            if "governance" in rel or "review" in rel or "standard" in rel
            or rel.endswith(("rules.yaml", "rules.yml", "policy.yaml"))
        ]
        review_signals = any(
            "review" in context.files[rel].lower() or "decision" in context.files[rel].lower()
            for rel in governance_files
        )
        if not governance_files:
            return ValidatorOutcome(
                status=FindingStatus.NOT_APPLICABLE,
                severity=Severity.INFO,
                confidence=0.8,
                message="项目未包含规范治理文件",
            )
        if review_signals:
            return ValidatorOutcome(
                status=FindingStatus.PASS,
                severity=Severity.INFO,
                confidence=0.85,
                message="治理记录包含审核/决策信号",
                file=governance_files[0],
            )
        return ValidatorOutcome(
            status=FindingStatus.REVIEW_REQUIRED,
            severity=Severity.MEDIUM,
            confidence=0.5,
            message="发现治理文件但无法确认审核记录完整性",
            file=governance_files[0],
        )


class EvaluationValidator(StaticValidator):
    validator_id = "evaluation"
    supported_rule_ids = ["AES-700-001", "AES-700-002"]
    supported_capabilities = ["evaluation"]
    supported_languages = []
    verification_types = ["STATIC", "RUNTIME"]

    def validate(self, context: ValidatorContext) -> ValidatorOutcome:
        rule_id = context.rule["rule_id"]
        evidence = context.evidence
        if rule_id == "AES-700-002":
            return self._acceptance_baseline(context, evidence)
        return self._gate_based_results(context, evidence)

    def _gate_based_results(
        self, context: ValidatorContext, evidence: Any
    ) -> ValidatorOutcome:
        result_files = [
            rel
            for rel in context.files
            if "result" in rel or "metrics" in rel or "experiment" in rel
            or rel.endswith(("metrics.json", "result.json"))
        ]
        if not result_files:
            return ValidatorOutcome(
                status=FindingStatus.PASS,
                severity=Severity.INFO,
                confidence=0.7,
                message="未发现实验/评估结果文件",
            )
        gate_signals = any(
            "gate" in context.files[rel].lower()
            or "threshold" in context.files[rel].lower()
            or "通过门禁" in context.files[rel]
            for rel in result_files
        )
        artifact_signals = any(
            "artifact" in context.files[rel].lower() or "evidence" in context.files[rel].lower()
            for rel in result_files
        )
        if gate_signals and artifact_signals:
            return ValidatorOutcome(
                status=FindingStatus.PASS,
                severity=Severity.INFO,
                confidence=0.85,
                message="实验结果包含 Gate 与 Artifact 证据",
                file=result_files[0],
            )
        if gate_signals:
            return ValidatorOutcome(
                status=FindingStatus.WARNING,
                severity=Severity.MEDIUM,
                confidence=0.6,
                message="实验结果含 Gate 定义但缺少 Artifact 证据",
                file=result_files[0],
            )
        return ValidatorOutcome(
            status=FindingStatus.FAIL,
            severity=Severity.HIGH,
            confidence=0.8,
            message="实验结果未使用 Gate/阈值判定（退出码不能代表通过）",
            file=result_files[0],
            evidence=[
                evidence.file_exists(file=result_files[0], exists=True, project_id=context.project_id)
            ],
        )

    def _acceptance_baseline(
        self, context: ValidatorContext, evidence: Any
    ) -> ValidatorOutcome:
        rels = set(context.files)
        declared = any(
            rel in rels
            for rel in ("Makefile", "tox.ini", "pytest.ini", "justfile")
        ) or any(
            "acceptance" in rel or "test" in rel or "eval" in rel for rel in rels
        )
        message = (
            "已声明验收/测试入口，但运行时验证需要 S9 Runtime Evaluation"
            if declared
            else "未发现可执行验收基线声明"
        )
        return ValidatorOutcome(
            status=FindingStatus.NOT_CHECKED,
            severity=Severity.INFO,
            confidence=0.5,
            message=message + "（AES-700-002 为 RUNTIME 验证，S8 静态阶段不判定 PASS/FAIL）",
        )
