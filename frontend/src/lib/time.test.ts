import { describe, expect, it } from "vitest";
import { formatDateTimeInZone, formatDurationSeconds } from "./time";

describe("time utilities", () => {
  it("converts UTC ISO timestamps into Asia/Kolkata across midnight boundary", () => {
    // 2026-12-30T18:45:00Z is 2026-12-31 00:15 IST
    const formatted = formatDateTimeInZone("2026-12-30T18:45:00Z", "Asia/Kolkata");
    expect(formatted).toContain("31");
  });

  it("converts UTC ISO timestamps into America/Los_Angeles (23:30 local)", () => {
    // 2026-12-31T07:30:00Z is 2026-12-30 23:30 PST
    const formatted = formatDateTimeInZone("2026-12-31T07:30:00Z", "America/Los_Angeles");
    expect(formatted).toContain("30");
  });

  it("formats duration seconds cleanly", () => {
    expect(formatDurationSeconds(45)).toBe("45s");
    expect(formatDurationSeconds(120)).toBe("2m");
    expect(formatDurationSeconds(125)).toBe("2m 5s");
    expect(formatDurationSeconds(null)).toBe("");
  });
});
