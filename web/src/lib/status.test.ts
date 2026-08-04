import { describe, expect, it } from "vitest";
import {
  auditStatusMeta,
  auditStatusLabel,
  findingStatusMeta,
  findingStatusLabel,
  formatDate,
  formatLineRange,
  requiresAction,
  REVIEW_REQUIRED_EXPLANATION,
  severityTone,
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
