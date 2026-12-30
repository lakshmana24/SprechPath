import { useState, type ReactNode } from "react";
import type { AppRoute } from "../lib/router";
import {
  Avatar,
  Badge,
  BrandWordmark,
  Button,
  Dialog,
  DropdownMenu,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
} from "./ui";

interface NavItem {
  key: "home" | "mocks" | "simulations" | "community" | "about";
  label: string;
  href: string;
  soon?: boolean;
}

const NAV_ITEMS: NavItem[] = [
  { key: "home", label: "Home", href: "/" },
  { key: "mocks", label: "Mock Exams", href: "/mocks" },
  { key: "simulations", label: "Simulations", href: "/simulations" },
  { key: "community", label: "Community", href: "/community", soon: true },
  { key: "about", label: "About", href: "/about" },
];

const FOOTER_LINKS = [
  { label: "About", href: "/about" },
  { label: "Privacy", href: "/privacy" },
  { label: "Terms", href: "/terms" },
  { label: "Licences", href: "/licences" },
];

export interface SwitcherExamOption {
  id: string;
  label: string;
  active: boolean;
}

function isNavActive(route: AppRoute, key: NavItem["key"]): boolean {
  if (key === "home") {
    return route.name === "home" || route.name === "select-exam";
  }
  if (key === "mocks") {
    return route.name === "mocks" || route.name === "mock";
  }
  return route.name === key;
}

interface AppShellProps {
  route: AppRoute;
  onNavigate: (path: string) => void;
  user: string | null;
  avatarId?: string | null;
  profileLabel?: string | null;
  enrolledExams?: SwitcherExamOption[];
  onSelectExam?: (profileId: string) => void;
  disclaimerText?: string | null;
  healthText?: string | null;
  healthError?: string | null;
  distractionFree?: boolean;
  onSwitchProfile?: () => void;
  onLogout?: () => void;
  children: ReactNode;
}

function ChevronDownIcon() {
  return (
    <svg
      aria-hidden="true"
      className="shrink-0"
      width="14"
      height="14"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="2.2"
      strokeLinecap="round"
      strokeLinejoin="round"
    >
      <path d="m6 9 6 6 6-6" />
    </svg>
  );
}

export function AppShell({
  route,
  onNavigate,
  user,
  avatarId,
  profileLabel,
  enrolledExams = [],
  onSelectExam,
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

            {user && !distractionFree && profileLabel && (
              <DropdownMenu
                align="end"
                trigger={
                  <button
                    type="button"
                    aria-label={`${profileLabel} (switch exam profile)`}
                    className="rz-btn rz-btn-secondary rz-btn-sm hidden md:inline-flex"
                  >
                    <span className="max-w-[200px] truncate">{profileLabel}</span>
                    <ChevronDownIcon />
                  </button>
                }
              >
                <DropdownMenuLabel>Your exams</DropdownMenuLabel>
                {enrolledExams.length > 0 ? (
                  enrolledExams.map((exam) => (
                    <DropdownMenuItem
                      key={exam.id}
                      onSelect={() => {
                        if (onSelectExam) {
                          onSelectExam(exam.id);
                        }
                      }}
                    >
                      <span className="truncate">{exam.label}</span>
                      {exam.active && (
                        <span
                          aria-label="Active exam"
                          className="shrink-0 text-xs font-bold"
                          style={{ color: "var(--rz-brand-text)" }}
                        >
                          ✓
                        </span>
                      )}
                    </DropdownMenuItem>
                  ))
                ) : (
                  <DropdownMenuItem
                    disabled
                    onSelect={() => undefined}
                  >
                    <span>{profileLabel}</span>
                  </DropdownMenuItem>
                )}
                {onSwitchProfile && (
                  <>
                    <DropdownMenuSeparator />
                    <DropdownMenuItem onSelect={onSwitchProfile}>
                      <span>Add exam</span>
                    </DropdownMenuItem>
                  </>
                )}
              </DropdownMenu>
            )}

            {user && (
              <DropdownMenu
                align="end"
                trigger={
                  <button
                    type="button"
                    aria-label={`${user} account menu`}
                    className="flex min-h-[40px] items-center gap-2 rounded-full border px-2 py-1 text-xs font-semibold transition-colors"
                    style={{
                      backgroundColor: "var(--rz-surface)",
                      borderColor: "var(--rz-border-strong)",
                      color: "var(--rz-ink)",
                    }}
                  >
                    <Avatar avatarId={avatarId} size={28} decorative />
                    <span className="hidden max-w-[110px] truncate sm:inline">
                      {user}
                    </span>
                    <ChevronDownIcon />
                  </button>
                }
              >
                <DropdownMenuLabel>
                  <div className="flex items-center gap-2.5">
                    <Avatar avatarId={avatarId} size={32} decorative />
                    <span className="truncate text-sm font-bold" style={{ color: "var(--rz-ink)" }}>
                      {user}
                    </span>
                  </div>
                </DropdownMenuLabel>
                <DropdownMenuSeparator />
                <DropdownMenuItem onSelect={() => go("/profile")}>
                  <span>Profile</span>
                </DropdownMenuItem>
                <DropdownMenuItem onSelect={() => go("/dashboard")}>
                  <span>Dashboard</span>
                </DropdownMenuItem>
                <DropdownMenuItem onSelect={() => go("/history")}>
                  <span>History</span>
                </DropdownMenuItem>
                <DropdownMenuItem onSelect={() => go("/preferences")}>
                  <span>Preferences</span>
                </DropdownMenuItem>
                {onLogout && (
                  <>
                    <DropdownMenuSeparator />
                    <DropdownMenuItem danger onSelect={onLogout}>
                      <span>Sign out</span>
                    </DropdownMenuItem>
                  </>
                )}
              </DropdownMenu>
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
        <div className="mx-auto flex w-full max-w-[1680px] flex-wrap items-center justify-between gap-3">
          <span>
            {disclaimerText ||
              "Practice estimate only, not an official result. Not affiliated with any official exam provider."}
          </span>
          <div className="flex flex-wrap items-center gap-4">
            <span className="font-medium">For exams and everyday</span>
            <nav aria-label="Footer navigation" className="flex flex-wrap items-center gap-3">
              {FOOTER_LINKS.map((item) => (
                <a
                  key={item.href}
                  href={item.href}
                  onClick={(e) => {
                    e.preventDefault();
                    go(item.href);
                  }}
                  className="font-semibold underline-offset-2 hover:underline"
                  style={{ color: "var(--rz-text-secondary)" }}
                >
                  {item.label}
                </a>
              ))}
            </nav>
          </div>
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

              <div className="grid grid-cols-2 gap-2 pt-1">
                {[
                  { label: "Profile", href: "/profile" },
                  { label: "Dashboard", href: "/dashboard" },
                  { label: "History", href: "/history" },
                  { label: "Preferences", href: "/preferences" },
                ].map((item) => (
                  <Button
                    key={item.href}
                    variant="secondary"
                    size="sm"
                    onClick={() => go(item.href)}
                  >
                    {item.label}
                  </Button>
                ))}
              </div>

              {profileLabel && onSwitchProfile && (
                <Button
                  variant="secondary"
                  onClick={() => {
                    setMoreOpen(false);
                    onSwitchProfile();
                  }}
                >
                  Add exam ({profileLabel})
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
