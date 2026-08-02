"""The 14 frozen standards domains (final plan section 8)."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Domain:
    code: str
    name: str
    description: str


DOMAINS: list[Domain] = [
    Domain("AES-100", "项目基础", "项目骨架、命名、依赖与验收基线"),
    Domain("AES-200", "Agent 架构", "Agent 结构、循环、终止条件与角色边界"),
    Domain("AES-300", "上下文工程", "上下文窗口、压缩、检索与提示工程"),
    Domain("AES-400", "记忆与知识库", "记忆分层、持久化与知识一致性"),
    Domain("AES-500", "工具与 MCP", "工具定义、调用边界、超时与 MCP 集成"),
    Domain("AES-600", "安全与权限", "凭据、授权、数据保护与安全沙箱"),
    Domain("AES-700", "评估", "评估数据集、指标、门禁与实验证据"),
    Domain("AES-800", "可观测性", "日志、追踪、审计与监控"),
    Domain("AES-900", "性能与成本", "延迟、Token 成本与资源效率"),
    Domain("AES-1000", "部署与运行", "打包、发布、环境与回滚"),
    Domain("AES-1100", "持续进化", "知识更新、规范演进与项目升级"),
    Domain("AES-1200", "多 Agent", "多 Agent 协作、通信与冲突仲裁"),
    Domain("AES-1300", "Coding Agent Harness", "开发工具适配、Skill 与自动化门禁"),
    Domain("AES-1400", "多模态与实时交互", "多模态输入输出与实时交互约束"),
]

DOMAIN_BY_CODE = {domain.code: domain for domain in DOMAINS}

# Deterministic keyword -> domain mapping used by the compiler.
DOMAIN_KEYWORDS: dict[str, tuple[str, ...]] = {
    "AES-100": ("项目", "仓库", "依赖", "配置", "验收基线", "project"),
    "AES-200": ("agent", "循环", "终止条件", "角色", "architecture"),
    "AES-300": ("上下文", "窗口", "压缩", "提示", "context", "token"),
    "AES-400": ("记忆", "知识库", "检索", "持久化", "memory", "rag"),
    "AES-500": ("工具", "mcp", "函数调用", "超时", "tool"),
    "AES-600": ("安全", "凭据", "授权", "权限", "沙箱", "token", "secret", "security"),
    "AES-700": ("评估", "指标", "门禁", "实验", "evaluation", "gate", "benchmark"),
    "AES-800": ("可观测性", "日志", "追踪", "审计", "observability", "log"),
    "AES-900": ("性能", "成本", "延迟", "token 成本", "performance", "latency", "cost"),
    "AES-1000": ("部署", "发布", "回滚", "环境", "deployment", "rollback"),
    "AES-1100": ("进化", "更新", "升级", "迁移", "evolution", "upgrade", "migration"),
    "AES-1200": ("多 agent", "协作", "通信", "仲裁", "multi-agent"),
    "AES-1300": ("harness", "skill", "适配器", "coding agent", "validator"),
    "AES-1400": ("多模态", "实时", "语音", "图像", "multimodal", "realtime"),
}


def infer_domain(text: str, atom_type: str | None = None) -> str:
    """Deterministically map knowledge text to a standards domain."""
    lowered = text.lower()
    for code, keywords in DOMAIN_KEYWORDS.items():
        if any(keyword in lowered for keyword in keywords):
            return code
    type_hints = {
        "Constraint": "AES-600",
        "Metric": "AES-700",
        "Procedure": "AES-300",
        "FailureMode": "AES-800",
        "ExperimentClaim": "AES-700",
    }
    if atom_type in type_hints:
        return type_hints[atom_type]
    return "AES-100"
