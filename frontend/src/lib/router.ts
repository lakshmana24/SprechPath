export type AppRoute =
  | { name: "home" }
  | { name: "select-exam" }
  | { name: "mocks" }
  | { name: "mock"; id: string }
  | { name: "simulations" }
  | { name: "simulation"; id: string }
  | { name: "dashboard" }
  | { name: "history" }
  | { name: "community" }
  | { name: "about" }
  | { name: "privacy" }
  | { name: "terms" }
  | { name: "licences" }
  | { name: "profile" }
  | { name: "preferences" }
  | { name: "lesen"; id: string }
  | { name: "hoeren"; id: string }
  | { name: "schreiben"; id: string }
  | { name: "sprechen" }
  | { name: "report"; id: string };

/** Convert legacy M1–M23 hash URLs (#dashboard, #mock=...) to real History paths. */
export function hashToPath(hash: string): string | null {
  const clean = hash.trim();
  if (!clean || clean === "#") {
    return null;
  }
  if (clean === "#dashboard") return "/dashboard";
  if (clean === "#history") return "/history";
  if (clean.startsWith("#mock=")) {
    const id = clean.slice("#mock=".length).trim();
    return id ? `/mock/${encodeURIComponent(id)}` : null;
  }
  if (clean.startsWith("#lesen=")) {
    const id = clean.slice("#lesen=".length).trim();
    return id ? `/lesen/${encodeURIComponent(id)}` : null;
  }
  if (clean.startsWith("#hoeren=")) {
    const id = clean.slice("#hoeren=".length).trim();
    return id ? `/hoeren/${encodeURIComponent(id)}` : null;
  }
  if (clean.startsWith("#schreiben=")) {
    const id = clean.slice("#schreiben=".length).trim();
    return id ? `/schreiben/${encodeURIComponent(id)}` : null;
  }
  if (clean.startsWith("#report=")) {
    const id = clean.slice("#report=".length).trim();
    return id ? `/report/${encodeURIComponent(id)}` : null;
  }
  return null;
}

export function parseRoute(pathname: string): AppRoute {
  const normalized = pathname.replace(/\/+$/, "") || "/";
  if (normalized === "/") return { name: "home" };
  if (normalized === "/select-exam") return { name: "select-exam" };
  if (normalized === "/mocks") return { name: "mocks" };
  if (normalized === "/simulations") return { name: "simulations" };
  if (normalized === "/dashboard") return { name: "dashboard" };
  if (normalized === "/history") return { name: "history" };
  if (normalized === "/community") return { name: "community" };
  if (normalized === "/about") return { name: "about" };
  if (normalized === "/privacy") return { name: "privacy" };
  if (normalized === "/terms") return { name: "terms" };
  if (normalized === "/licences") return { name: "licences" };
  if (normalized === "/profile") return { name: "profile" };
  if (normalized === "/preferences") return { name: "preferences" };
  if (normalized === "/sprechen") return { name: "sprechen" };

  const segments = normalized.split("/").filter(Boolean);
  if (segments.length === 2) {
    const [prefix, rawId] = segments;
    const id = decodeURIComponent(rawId ?? "");
    if (!id) return { name: "home" };
    if (prefix === "mock") return { name: "mock", id };
    if (prefix === "lesen") return { name: "lesen", id };
    if (prefix === "hoeren") return { name: "hoeren", id };
    if (prefix === "schreiben") return { name: "schreiben", id };
    if (prefix === "report") return { name: "report", id };
    if (prefix === "simulations") return { name: "simulation", id };
  }
  return { name: "home" };
}

export function routeToPath(route: AppRoute): string {
  switch (route.name) {
    case "home":
      return "/";
    case "select-exam":
      return "/select-exam";
    case "mocks":
      return "/mocks";
    case "mock":
      return `/mock/${encodeURIComponent(route.id)}`;
    case "simulations":
      return "/simulations";
    case "simulation":
      return `/simulations/${encodeURIComponent(route.id)}`;
    case "dashboard":
      return "/dashboard";
    case "history":
      return "/history";
    case "community":
      return "/community";
    case "about":
      return "/about";
    case "privacy":
      return "/privacy";
    case "terms":
      return "/terms";
    case "licences":
      return "/licences";
    case "profile":
      return "/profile";
    case "preferences":
      return "/preferences";
    case "lesen":
      return `/lesen/${encodeURIComponent(route.id)}`;
    case "hoeren":
      return `/hoeren/${encodeURIComponent(route.id)}`;
    case "schreiben":
      return `/schreiben/${encodeURIComponent(route.id)}`;
    case "sprechen":
      return "/sprechen";
    case "report":
      return `/report/${encodeURIComponent(route.id)}`;
  }
}

export function navigateTo(path: string, replace = false): void {
  if (typeof window === "undefined") {
    return;
  }
  if (replace) {
    window.history.replaceState({}, "", path);
  } else if (window.location.pathname !== path || window.location.hash) {
    window.history.pushState({}, "", path);
  }
  window.dispatchEvent(new PopStateEvent("popstate"));
}
