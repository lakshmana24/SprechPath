import { useState, type ReactNode } from "react";
import type { AppRoute } from "../lib/router";
import { Badge, BrandWordmark, Button, Dialog, ThemeToggle } from "./ui";

interface NavItem {
  key: "home" | "mocks" | "simulations" | "dashboard" | "history" | "community" | "about";
  label: string;
  href: string;
  soon?: boolean;
}

const NAV_ITEMS: NavItem[] = [
  { key: "home", label: "Home", href: "/" },
  { key: "mocks", label: "Mock Exams", href: "/mocks" },
  { key: "simulations", label: "Simulations", href: "/simulations" },
  { key: "dashboard", label: "Dashboard", href: "/dashboard" },
  { key: "history", label: "History", href: "/history" },
  { key: "community", label: "Community", href: "/community", soon: true },
  { key: "about", label: "About", href: "/about" },
];

function isNavActive(route: AppRoute, key: NavItem["key"]): boolean {
  if (key === "home") {
    return route.name === "home" || route.name === "select-exam";
  }
  if (key === "mocks") {
    return route.name === "mocks" || route.name === "mock";
  }
  if (key === "history") {
    return route.name === "history" || route.name === "report";
  }
  return route.name === key;
}

interface AppShellProps {
  route: AppRoute;
  onNavigate: (path: string) => void;
  user: string | null;
  profileLabel?: string | null;
  disclaimerText?: string | null;
  healthText?: string | null;
  healthError?: string | null;
  distractionFree?: boolean;
  onSwitchProfile?: () => void;
  onLogout?: () => void;
  children: ReactNode;
}

export function AppShell({
  route,
  onNavigate,
  user,
  profileLabel,
  disclaimerText,
  healthText,
  healthError,
  distractionFree = false,
  onSwitchProfile,
  onLogout,
  children,
}: AppShellProps) {
  const [moreOpen, setMoreOpen] = useState(false);

  function go(path: string) {
    setMoreOpen(false);
    onNavigate(path);
  }

  return (
    <div
      className="flex min-h-screen flex-col"
      style={{ backgroundColor: "var(--rz-bg)", color: "var(--rz-ink)" }}
    >
      <header
        className="sticky top-0 border-b"
        style={{
          backgroundColor: "var(--rz-surface)",
          borderColor: "var(--rz-border)",
          zIndex: "var(--rz-z-sticky)",
        }}
      >
        <div className="mx-auto flex w-full max-w-[1680px] items-center justify-between gap-3 px-4 py-2.5 sm:px-6 lg:px-8">
          <div className="flex min-w-0 items-center gap-4">
            <a
              href="/"
              onClick={(e) => {
                e.preventDefault();
                go("/");
              }}
              className="flex shrink-0 items-center gap-2.5 rounded-lg py-1"
              title="Go to Home"
            >
              <BrandWordmark sizePx={18} />
            </a>

            {user && !distractionFree && (
              <nav
                aria-label="Primary navigation"
                className="hidden items-center gap-1 lg:flex"
              >
                {NAV_ITEMS.map((item) => {
                  const active = isNavActive(route, item.key);
                  return (
                    <a
                      key={item.key}
                      href={item.href}
                      aria-current={active ? "page" : undefined}
                      onClick={(e) => {
                        e.preventDefault();
                        go(item.href);
                      }}
                      className="flex min-h-[40px] items-center gap-1.5 rounded-lg px-2.5 py-1.5 text-xs font-semibold transition-colors"
                      style={{
                        backgroundColor: active
                          ? "var(--rz-brand-soft)"
                          : "transparent",
                        color: active
                          ? "var(--rz-brand-soft-text)"
                          : "var(--rz-text-secondary)",
                      }}
                    >
                      <span>{item.label}</span>
                      {item.soon && (
                        <span
                          className="rounded-full border px-1.5 py-0.5 text-[10px] font-semibold"
                          style={{
                            backgroundColor: "var(--rz-surface-muted)",
                            borderColor: "var(--rz-border)",
                            color: "var(--rz-text-muted)",
                          }}
                        >
                          Soon
                        </span>
                      )}
                    </a>
                  );
                })}
              </nav>
            )}

            {!user && (
              <span
                className="hidden text-xs font-medium sm:inline"
                style={{ color: "var(--rz-text-muted)" }}
              >
                For exams and everyday
              </span>
            )}
          </div>

          <div className="flex shrink-0 items-center gap-2">
            {healthError && (
              <Badge tone="danger" className="hidden sm:inline-flex">
                Offline
              </Badge>
            )}
            {!healthError && healthText && !user && (
              <Badge tone="success" className="hidden sm:inline-flex">
                {healthText}
              </Badge>
            )}

            {user && !distractionFree && profileLabel && onSwitchProfile && (
              <button
                type="button"
                onClick={onSwitchProfile}
                aria-label={`${profileLabel} (switch exam profile)`}
                title="Switch exam profile"
                className="rz-btn rz-btn-secondary rz-btn-sm hidden md:inline-flex"
              >
                {profileLabel}
              </button>
            )}

            <ThemeToggle compact />

            {user && onLogout && (
              <button
                type="button"
                onClick={onLogout}
                className="rz-btn rz-btn-secondary rz-btn-sm hidden sm:inline-flex"
              >
                Sign out ({user})
              </button>
            )}
          </div>
        </div>
      </header>

      <main
        className={`mx-auto w-full max-w-[1680px] flex-1 px-4 py-5 sm:px-6 sm:py-6 lg:px-8 ${
          user && !distractionFree ? "pb-24 lg:pb-8" : ""
        }`}
      >
        {children}
      </main>

      <footer
        className={`border-t px-4 py-4 text-xs sm:px-6 ${
          user && !distractionFree ? "mb-16 lg:mb-0" : ""
        }`}
        style={{
          borderColor: "var(--rz-border)",
          color: "var(--rz-text-muted)",
        }}
      >
        <div className="mx-auto flex w-full max-w-[1680px] flex-wrap items-center justify-between gap-2">
          <span>
            {disclaimerText ||
              "Practice estimate only, not an official result. Not affiliated with any official exam provider."}
          </span>
          <span className="font-medium">For exams and everyday</span>
        </div>
      </footer>

      {user && !distractionFree && (
        <>
          <nav
            aria-label="Mobile navigation"
            className="fixed bottom-0 left-0 right-0 grid grid-cols-4 gap-1 border-t px-2 py-1.5 lg:hidden"
            style={{
              backgroundColor: "var(--rz-surface)",
              borderColor: "var(--rz-border)",
              zIndex: "var(--rz-z-sticky)",
            }}
          >
            {[
              { key: "home" as const, label: "Home", href: "/" },
              { key: "mocks" as const, label: "Mocks", href: "/mocks" },
              {
                key: "simulations" as const,
                label: "Sims",
                href: "/simulations",
              },
            ].map((item) => {
              const active = isNavActive(route, item.key);
              return (
                <a
                  key={item.key}
                  href={item.href}
                  aria-current={active ? "page" : undefined}
                  onClick={(e) => {
                    e.preventDefault();
                    go(item.href);
                  }}
                  className="flex min-h-[44px] items-center justify-center rounded-lg px-2 text-xs font-semibold"
                  style={{
                    backgroundColor: active
                      ? "var(--rz-brand-soft)"
                      : "transparent",
                    color: active
                      ? "var(--rz-brand-soft-text)"
                      : "var(--rz-text-secondary)",
                  }}
                >
                  {item.label}
                </a>
              );
            })}
            <button
              type="button"
              onClick={() => setMoreOpen(true)}
              aria-expanded={moreOpen}
              className="flex min-h-[44px] items-center justify-center rounded-lg px-2 text-xs font-semibold"
              style={{
                backgroundColor: moreOpen
                  ? "var(--rz-brand-soft)"
                  : "transparent",
                color: moreOpen
                  ? "var(--rz-brand-soft-text)"
                  : "var(--rz-text-secondary)",
              }}
            >
              More
            </button>
          </nav>

          <Dialog
            open={moreOpen}
            onOpenChange={setMoreOpen}
            title="Navigation"
            description="Jump to any page or manage your active exam profile."
          >
            <div className="flex flex-col gap-2">
              {NAV_ITEMS.map((item) => {
                const active = isNavActive(route, item.key);
                return (
                  <a
                    key={item.key}
                    href={item.href}
                    aria-current={active ? "page" : undefined}
                    onClick={(e) => {
                      e.preventDefault();
                      go(item.href);
                    }}
                    className="flex min-h-[44px] items-center justify-between rounded-xl border px-3.5 text-sm font-semibold"
                    style={{
                      backgroundColor: active
                        ? "var(--rz-brand-soft)"
                        : "var(--rz-surface-subtle)",
                      borderColor: active
                        ? "var(--rz-brand-border)"
                        : "var(--rz-border)",
                      color: active
                        ? "var(--rz-brand-soft-text)"
                        : "var(--rz-ink)",
                    }}
                  >
                    <span>{item.label}</span>
                    {item.soon && <Badge tone="neutral">Soon</Badge>}
                  </a>
                );
              })}

              {profileLabel && onSwitchProfile && (
                <Button
                  variant="secondary"
                  onClick={() => {
                    setMoreOpen(false);
                    onSwitchProfile();
                  }}
                >
                  Switch profile ({profileLabel})
                </Button>
              )}

              {onLogout && (
                <Button
                  variant="danger"
                  onClick={() => {
                    setMoreOpen(false);
                    onLogout();
                  }}
                >
                  Sign out ({user})
                </Button>
              )}

              <Button variant="ghost" onClick={() => setMoreOpen(false)}>
                Close
              </Button>
            </div>
          </Dialog>
        </>
      )}
    </div>
  );
}
