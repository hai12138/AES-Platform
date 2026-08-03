import { describe, expect, it } from "vitest";
import { escapeHtml } from "../components/MarkdownSafe";
import { ApiError } from "./client";

describe("api client contract", () => {
  it("escapes html to prevent XSS", () => {
    expect(escapeHtml("<script>alert(1)</script>")).toBe(
      "&lt;script&gt;alert(1)&lt;/script&gt;",
    );
  });

  it("ApiError carries status and trace id", () => {
    const error = new ApiError(500, "boom", "TRC-1");
    expect(error.status).toBe(500);
    expect(error.traceId).toBe("TRC-1");
    expect(error.message).toBe("boom");
  });
});
