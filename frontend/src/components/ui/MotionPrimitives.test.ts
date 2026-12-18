import { afterEach, describe, expect, it, vi } from "vitest";
import { prefersReducedMotion } from "../../lib/motion";

describe("prefersReducedMotion", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("returns false when window is absent or reduced motion is not set", () => {
    expect(prefersReducedMotion()).toBe(false);

    vi.stubGlobal("window", {
      matchMedia: () => ({ matches: false }),
    });
    expect(prefersReducedMotion()).toBe(false);
  });

  it("returns true when prefers-reduced-motion matches", () => {
    vi.stubGlobal("window", {
      matchMedia: (query: string) => ({
        matches: query === "(prefers-reduced-motion: reduce)",
      }),
    });
    expect(prefersReducedMotion()).toBe(true);
  });
});
