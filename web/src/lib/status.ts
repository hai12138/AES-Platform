/* Pure status/label mapping for the E2 UI (unit-testable, no React). */

export type Tone = "ok" | "warn" | "err" | "info" | "dim";

export interface StatusMeta {
  label: string;
  tone: Tone;
}

const AUDIT_STATUS: Record<string, StatusMeta> = {
  PASSED: { label: "通过", tone: "ok" },
  REVIEW_REQUIRED: { label: "待审查", tone: "warn" },
  FAILED: { label: "未通过", tone: "err" },
  COMPLETED: { label: "已完成", tone: "info" },
  CREATED: { label: "已创建", tone: "info" },
  QUEUED: { label: "排队中", tone: "info" },
  RUNNING: { label: "运行中", tone: "info" },
  CANCELLED: { label: "已取消", tone: "dim" },
  INTERRUPTED: { label: "已中断", tone: "warn" },
};

export const REVIEW_REQUIRED_EXPLANATION =
  "自动分析已完成，发现需要你确认的问题或建议。请在“审查”中逐条查看并批准或拒绝。";

export function auditStatusMeta(status: string | undefined | null): StatusMeta {
  const key = (status ?? "").toUpperCase();
  return (
    AUDIT_STATUS[key] ?? {
      label: status || "未知",
      tone: "dim",
    }
  );
}

export function auditStatusLabel(status: string | undefined | null): string {
  return auditStatusMeta(status).label;
}

const FINDING_STATUS: Record<string, StatusMeta> = {
  PASS: { label: "通过", tone: "ok" },
  FAIL: { label: "失败", tone: "err" },
  REVIEW_REQUIRED: { label: "待审查", tone: "warn" },
  WARNING: { label: "警告", tone: "warn" },
  ERROR: { label: "错误", tone: "err" },
  NOT_CHECKED: { label: "未检查", tone: "dim" },
  EXEMPTED: { label: "豁免", tone: "info" },
  NOT_APPLICABLE: { label: "不适用", tone: "dim" },
};

export function findingStatusMeta(status: string | undefined | null): StatusMeta {
  const key = (status ?? "").toUpperCase();
  return (
    FINDING_STATUS[key] ?? {
      label: status || "未知",
      tone: "dim",
    }
  );
}

export function findingStatusLabel(status: string | undefined | null): string {
  return findingStatusMeta(status).label;
}

const SEVERITY_TONE: Record<string, Tone> = {
  CRITICAL: "err",
  HIGH: "err",
  MEDIUM: "warn",
  LOW: "info",
  INFO: "info",
};

export function severityTone(severity: string | undefined | null): Tone {
  return SEVERITY_TONE[(severity ?? "").toUpperCase()] ?? "dim";
}

export function requiresAction(status: string | undefined | null): boolean {
  const key = (status ?? "").toUpperCase();
  return !["PASS", "EXEMPTED", "NOT_APPLICABLE"].includes(key);
}

// ---------------------------------------------------------------------------
// E3 task / run / review statuses (S13 §1). Underlying enums are unchanged;
// the UI renders the Chinese meaning + a next step.
// ---------------------------------------------------------------------------

const TASK_STATUS: Record<string, StatusMeta & { next?: string }> = {
  DRAFT: { label: "草稿", tone: "dim", next: "生成计划后即可启动。" },
  PLAN_REVIEW_REQUIRED: {
    label: "待批准计划",
    tone: "warn",
    next: "请审阅计划并批准，确认文件范围、测试命令与预算。",
  },
  READY: { label: "可执行", tone: "info", next: "批准的计划已就绪，可启动任务。" },
  RUNNING: { label: "运行中", tone: "info", next: "AES 正在监督执行，无需操作。" },
  WAITING_APPROVAL: {
    label: "待最终批准",
    tone: "warn",
    next: "验收全部通过，请批准结果以完成任务；或拒绝进入修复。",
  },
  NEEDS_REPAIR: { label: "需修复", tone: "err", next: "上一轮未通过验收，AES 已生成修复任务。" },
  TEST_FAILED: { label: "测试失败", tone: "err", next: "AES 独立测试未通过，已记录证据。" },
  REVIEW_FAILED: { label: "审查未通过", tone: "err", next: "独立审查未通过，请查看失败项。" },
  POLICY_VIOLATION: { label: "策略违规", tone: "err", next: "越界或违规行为已终止，请人工处理。" },
  BUDGET_EXHAUSTED: { label: "预算耗尽", tone: "warn", next: "达到模型请求上限，已暂停。" },
  COMPLETED: { label: "已完成", tone: "ok" },
  FAILED: { label: "失败", tone: "err", next: "执行失败，请查看日志。" },
  CANCELLED: { label: "已取消", tone: "dim" },
};

export function taskStatusMeta(status: string | undefined | null): StatusMeta & { next?: string } {
  const key = (status ?? "").toUpperCase();
  return (
    TASK_STATUS[key] ?? { label: status || "未知", tone: "dim", next: "" }
  );
}

export function taskStatusLabel(status: string | undefined | null): string {
  return taskStatusMeta(status).label;
}

const RUN_STATUS: Record<string, StatusMeta & { next?: string }> = {
  PLANNED: { label: "已规划", tone: "dim" },
  RUNNING: { label: "运行中", tone: "info" },
  TESTING: { label: "AES 测试中", tone: "info" },
  REVIEWING: { label: "独立审查中", tone: "info" },
  COMPLETED: { label: "已通过", tone: "ok", next: "验收通过，等待你的最终批准。" },
  REVIEW_FAILED: { label: "审查未通过", tone: "err", next: "请查看审查失败项。" },
  POLICY_VIOLATION: { label: "策略违规", tone: "err", next: "越界或违规已终止。" },
  BUDGET_EXHAUSTED: { label: "预算耗尽", tone: "warn", next: "达到模型请求上限。" },
  CANCELLED: { label: "已取消", tone: "dim" },
  FAILED: { label: "失败", tone: "err" },
  APPROVED: { label: "已批准", tone: "ok" },
  REJECTED: { label: "已拒绝", tone: "err" },
};

export function runStatusMeta(status: string | undefined | null): StatusMeta & { next?: string } {
  const key = (status ?? "").toUpperCase();
  return RUN_STATUS[key] ?? { label: status || "未知", tone: "dim", next: "" };
}

export function runStatusLabel(status: string | undefined | null): string {
  return runStatusMeta(status).label;
}

const REVIEW_RESULT: Record<string, StatusMeta> = {
  PASS: { label: "审查通过", tone: "ok" },
  REVIEW_REQUIRED: { label: "需人工确认", tone: "warn" },
  POLICY_VIOLATION: { label: "策略违规", tone: "err" },
  FAIL: { label: "未通过", tone: "err" },
};

export function reviewResultMeta(status: string | undefined | null): StatusMeta {
  const key = (status ?? "").toUpperCase();
  return REVIEW_RESULT[key] ?? { label: status || "未知", tone: "dim" };
}

// Provider control modes (S13 §3).
const CONTROL_MODE: Record<string, StatusMeta & { desc: string }> = {
  AES_MANAGED: {
    label: "AES 指定模型服务",
    tone: "info",
    desc: "AES 从所选模型服务连接解析地址、模型与密钥并注入执行器。",
  },
  HOST_MANAGED: {
    label: "Host 自行管理模型",
    tone: "info",
    desc: "模型由 Coding Agent 执行器管理，AES 不注入模型配置。",
  },
  HOST_FIXED: {
    label: "Host 固定模型",
    tone: "warn",
    desc: "执行器的模型固定，AES 无法修改。",
  },
  UNSUPPORTED: { label: "不受支持", tone: "err", desc: "" },
};

export function controlModeMeta(mode: string | undefined | null): StatusMeta & { desc: string } {
  const key = (mode ?? "").toUpperCase();
  return CONTROL_MODE[key] ?? { label: mode || "未知", tone: "dim", desc: "" };
}

// Event origin labels (S13 §5): the event stream distinguishes the Coding
// Agent / AES 测试执行器 / 独立审查器 instead of stamping everything "host".
const EVENT_SOURCE: Record<string, StatusMeta> = {
  "coding-agent": { label: "Coding Agent", tone: "info" },
  "aes-test-executor": { label: "AES 测试执行器", tone: "ok" },
  "aes-reviewer": { label: "独立审查器", tone: "ok" },
  aes: { label: "AES", tone: "info" },
  model: { label: "模型", tone: "info" },
  host: { label: "执行器", tone: "info" },
};

export function eventSourceMeta(source: string | undefined | null): StatusMeta {
  const key = (source ?? "").toLowerCase();
  return EVENT_SOURCE[key] ?? { label: source || "aes", tone: "dim" };
}

// Test-result interpreter provenance (S13 §5).
const ENV_SOURCE: Record<string, string> = {
  "project-specified": "项目指定解释器",
  "project-venv": "项目虚拟环境",
  configured: "配置的 Python Runtime",
  "path-probe": "PATH 探测（py/python）",
  error: "解析失败",
};

export function envSourceLabel(source: string | undefined | null): string {
  return ENV_SOURCE[(source ?? "").toLowerCase()] ?? (source || "—");
}

export function workspaceStatusMeta(status: string | undefined | null): StatusMeta {
  const key = (status ?? "").toUpperCase();
  if (key === "READY") return { label: "已就绪", tone: "ok" };
  if (key === "SETUP_REQUIRED") return { label: "待初始化", tone: "warn" };
  return { label: status || "未知", tone: "dim" };
}

export function formatDate(value: string | null | undefined): string {
  if (!value) return "—";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "—";
  return date.toLocaleString("zh-CN", { hour12: false });
}

export function formatLineRange(
  start: number | null | undefined,
  end: number | null | undefined,
): string | null {
  if (start == null && end == null) return null;
  if (start == null) return `L${end}`;
  if (end == null || end === start) return `L${start}`;
  return `L${start}-L${end}`;
}
