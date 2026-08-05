import { describe, expect, it } from "vitest";
import {
  auditStatusMeta,
  auditStatusLabel,
  controlModeMeta,
  envSourceLabel,
  eventSourceMeta,
  findingStatusMeta,
  findingStatusLabel,
  formatDate,
  formatLineRange,
  requiresAction,
  REVIEW_REQUIRED_EXPLANATION,
  reviewResultMeta,
  runStatusMeta,
  severityTone,
  taskStatusMeta,
  workspaceStatusMeta,
} from "./status";

describe("audit status mapping", () => {
  it("maps REVIEW_REQUIRED to a user-friendly label", () => {
    expect(auditStatusLabel("REVIEW_REQUIRED")).toBe("待审查");
    expect(auditStatusMeta("REVIEW_REQUIRED").tone).toBe("warn");
  });

  it("maps PASSED / FAILED / unknown", () => {
    expect(auditStatusLabel("PASSED")).toBe("通过");
    expect(auditStatusLabel("FAILED")).toBe("未通过");
    expect(auditStatusMeta("BOGUS").label).toBe("BOGUS");
    expect(auditStatusMeta(null).label).toBe("未知");
  });

  it("provides a human explanation for REVIEW_REQUIRED", () => {
    expect(REVIEW_REQUIRED_EXPLANATION).toContain("需要你确认");
  });
});

describe("finding status mapping", () => {
  it("maps PASS / FAIL / NOT_CHECKED", () => {
    expect(findingStatusLabel("PASS")).toBe("通过");
    expect(findingStatusLabel("FAIL")).toBe("失败");
    expect(findingStatusLabel("NOT_CHECKED")).toBe("未检查");
    expect(findingStatusMeta("REVIEW_REQUIRED").label).toBe("待审查");
  });

  it("requiresAction excludes auto-resolved statuses", () => {
    expect(requiresAction("FAIL")).toBe(true);
    expect(requiresAction("REVIEW_REQUIRED")).toBe(true);
    expect(requiresAction("WARNING")).toBe(true);
    expect(requiresAction("PASS")).toBe(false);
    expect(requiresAction("EXEMPTED")).toBe(false);
    expect(requiresAction("NOT_APPLICABLE")).toBe(false);
  });
});

describe("severity tone", () => {
  it("maps severities to tones", () => {
    expect(severityTone("HIGH")).toBe("err");
    expect(severityTone("MEDIUM")).toBe("warn");
    expect(severityTone("LOW")).toBe("info");
    expect(severityTone("INFO")).toBe("info");
    expect(severityTone("bogus")).toBe("dim");
  });
});

describe("workspace status", () => {
  it("maps READY / SETUP_REQUIRED", () => {
    expect(workspaceStatusMeta("READY").label).toBe("已就绪");
    expect(workspaceStatusMeta("SETUP_REQUIRED").label).toBe("待初始化");
  });
});

describe("task / run / review statuses (S13 §1)", () => {
  it("maps task statuses to Chinese labels + next steps", () => {
    expect(taskStatusMeta("WAITING_APPROVAL").label).toBe("待最终批准");
    expect(taskStatusMeta("WAITING_APPROVAL").next).toBeTruthy();
    expect(taskStatusMeta("PLAN_REVIEW_REQUIRED").label).toBe("待批准计划");
    expect(taskStatusMeta("COMPLETED").label).toBe("已完成");
    expect(taskStatusMeta("bogus").label).toBe("bogus");
  });

  it("maps run statuses to Chinese labels", () => {
    expect(runStatusMeta("REVIEW_FAILED").label).toBe("审查未通过");
    expect(runStatusMeta("TESTING").label).toBe("AES 测试中");
    expect(runStatusMeta("APPROVED").label).toBe("已批准");
  });

  it("maps review results to Chinese labels", () => {
    expect(reviewResultMeta("PASS").label).toBe("审查通过");
    expect(reviewResultMeta("POLICY_VIOLATION").label).toBe("策略违规");
  });
});

describe("provider control modes (S13 §3)", () => {
  it("maps the three control modes to readable labels + descriptions", () => {
    expect(controlModeMeta("AES_MANAGED").label).toBe("AES 指定模型服务");
    expect(controlModeMeta("HOST_MANAGED").label).toBe("Host 自行管理模型");
    expect(controlModeMeta("HOST_MANAGED").desc).toContain("Coding Agent");
    expect(controlModeMeta("HOST_FIXED").label).toBe("Host 固定模型");
  });
});

describe("event origin + interpreter provenance (S13 §5)", () => {
  it("distinguishes Coding Agent / AES 测试执行器 / 独立审查器", () => {
    expect(eventSourceMeta("coding-agent").label).toBe("Coding Agent");
    expect(eventSourceMeta("aes-test-executor").label).toBe("AES 测试执行器");
    expect(eventSourceMeta("aes-reviewer").label).toBe("独立审查器");
    expect(eventSourceMeta("host").label).toBe("执行器");
  });

  it("labels interpreter provenance", () => {
    expect(envSourceLabel("project-venv")).toBe("项目虚拟环境");
    expect(envSourceLabel("configured")).toBe("配置的 Python Runtime");
    expect(envSourceLabel("path-probe")).toBe("PATH 探测（py/python）");
    expect(envSourceLabel("error")).toBe("解析失败");
    expect(envSourceLabel(null)).toBe("—");
  });
});

describe("formatting helpers", () => {
  it("formats line ranges", () => {
    expect(formatLineRange(5, 10)).toBe("L5-L10");
    expect(formatLineRange(5, 5)).toBe("L5");
    expect(formatLineRange(5, null)).toBe("L5");
    expect(formatLineRange(null, null)).toBeNull();
  });

  it("formats dates safely", () => {
    expect(formatDate(null)).toBe("—");
    expect(formatDate("not-a-date")).toBe("—");
    expect(formatDate("2026-08-04T10:00:00")).not.toBe("—");
  });
});
