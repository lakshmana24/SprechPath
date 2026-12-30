import { describe, expect, it } from "vitest";
import { hashToPath, parseRoute, routeToPath } from "./router";

describe("router", () => {
  it("parses static and dynamic app routes", () => {
    expect(parseRoute("/")).toEqual({ name: "home" });
    expect(parseRoute("/mocks")).toEqual({ name: "mocks" });
    expect(parseRoute("/simulations/")).toEqual({ name: "simulations" });
    expect(parseRoute("/simulations/restaurant_order")).toEqual({
      name: "simulation",
      id: "restaurant_order",
    });
    expect(parseRoute("/dashboard")).toEqual({ name: "dashboard" });
    expect(parseRoute("/history")).toEqual({ name: "history" });
    expect(parseRoute("/community")).toEqual({ name: "community" });
    expect(parseRoute("/about")).toEqual({ name: "about" });
    expect(parseRoute("/privacy")).toEqual({ name: "privacy" });
    expect(parseRoute("/terms")).toEqual({ name: "terms" });
    expect(parseRoute("/licences")).toEqual({ name: "licences" });
    expect(parseRoute("/profile")).toEqual({ name: "profile" });
    expect(parseRoute("/preferences")).toEqual({ name: "preferences" });
    expect(parseRoute("/lesen/abc-123")).toEqual({ name: "lesen", id: "abc-123" });
    expect(parseRoute("/mock/m-1")).toEqual({ name: "mock", id: "m-1" });
    expect(parseRoute("/report/r-9")).toEqual({ name: "report", id: "r-9" });
    expect(parseRoute("/unknown")).toEqual({ name: "home" });
  });

  it("maps legacy hash URLs to real History paths", () => {
    expect(hashToPath("#dashboard")).toBe("/dashboard");
    expect(hashToPath("#history")).toBe("/history");
    expect(hashToPath("#mock=xyz")).toBe("/mock/xyz");
    expect(hashToPath("#lesen=l1")).toBe("/lesen/l1");
    expect(hashToPath("#hoeren=h1")).toBe("/hoeren/h1");
    expect(hashToPath("#schreiben=s1")).toBe("/schreiben/s1");
    expect(hashToPath("#report=rep1")).toBe("/report/rep1");
    expect(hashToPath("#")).toBeNull();
    expect(hashToPath("")).toBeNull();
  });

  it("round-trips routeToPath and parseRoute", () => {
    const routes = [
      { name: "home" as const },
      { name: "mocks" as const },
      { name: "mock" as const, id: "id-1" },
      { name: "history" as const },
      { name: "report" as const, id: "rep-2" },
    ];
    for (const r of routes) {
      expect(parseRoute(routeToPath(r))).toEqual(r);
    }
  });
});
