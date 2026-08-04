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
