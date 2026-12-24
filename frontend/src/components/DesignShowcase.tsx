import { useState } from "react";
import {
  Badge,
  BrandWordmark,
  Button,
  Card,
  Dialog,
  EmptyState,
  ErrorState,
  IconButton,
  Input,
  PageHeader,
  ProgressBar,
  Select,
  Skeleton,
  Table,
  Tabs,
  Textarea,
  ThemeToggle,
  Toast,
  Tooltip,
  TooltipProvider,
  type BadgeTone,
} from "./ui";

const SWATCH_GROUPS: { label: string; items: { name: string; varName: string }[] }[] = [
  {
    label: "Surfaces & ink",
    items: [
      { name: "Canvas", varName: "--rz-bg" },
      { name: "Surface", varName: "--rz-surface" },
      { name: "Muted", varName: "--rz-surface-muted" },
      { name: "Border", varName: "--rz-border" },
      { name: "Ink", varName: "--rz-ink" },
      { name: "Muted Ink", varName: "--rz-text-muted" },
    ],
  },
  {
    label: "Brand purple",
    items: [
      { name: "Brand", varName: "--rz-brand" },
      { name: "Brand Hover", varName: "--rz-brand-hover" },
      { name: "Brand Text", varName: "--rz-brand-text" },
      { name: "Brand Soft", varName: "--rz-brand-soft" },
    ],
  },
  {
    label: "Module & feature accents",
    items: [
      { name: "Lesen", varName: "--rz-lesen" },
      { name: "Hören", varName: "--rz-hoeren" },
      { name: "Schreiben", varName: "--rz-schreiben" },
      { name: "Sprechen", varName: "--rz-sprechen" },
      { name: "Mock", varName: "--rz-mock" },
      { name: "Simulations", varName: "--rz-sim" },
    ],
  },
];

const MODULE_ROWS: { id: string; module: string; tone: BadgeTone; structure: string }[] = [
  { id: "lesen", module: "Lesen", tone: "lesen", structure: "4 parts · 20 items · 30 min" },
  { id: "hoeren", module: "Hören", tone: "hoeren", structure: "4 parts · 20 items · 30 min" },
  { id: "schreiben", module: "Schreiben", tone: "schreiben", structure: "2 tasks · 30 min" },
  { id: "sprechen", module: "Sprechen", tone: "sprechen", structure: "3 parts · ~15 min" },
];

export function DesignShowcase() {
  const [selectVal, setSelectVal] = useState("de-goethe-a2");
  const [dialogOpen, setDialogOpen] = useState(false);
  const [toastVisible, setToastVisible] = useState(true);

  return (
    <TooltipProvider>
      <div
        className="min-h-screen px-4 py-8 sm:px-8"
        style={{ backgroundColor: "var(--rz-bg)", color: "var(--rz-ink)" }}
      >
        <div className="mx-auto w-full max-w-[1680px] space-y-8">
          <nav
            aria-label="Design preview bar"
            className="rz-card flex flex-wrap items-center justify-between gap-4 px-5 py-3"
          >
            <div className="flex items-center gap-4">
              <BrandWordmark sizePx={18} />
              <span
                className="text-xs font-medium"
                style={{ color: "var(--rz-text-muted)" }}
              >
                For exams and everyday
              </span>
            </div>
            <div className="flex items-center gap-2">
              <ThemeToggle />
              <a href="/" className="rz-btn rz-btn-ghost rz-btn-sm">
                Back to app
              </a>
            </div>
          </nav>

          <PageHeader
            badge="Dev only · /design"
            badgeTone="brand"
            title="Rumzhi Design System"
            description="Tokens, typography, brand assets, and accessible Radix-backed components verified in light and dark themes."
          />

          <section className="space-y-4">
            <h2 className="text-lg font-bold">Wordmark &amp; brand assets</h2>
            <Card className="flex flex-wrap items-center justify-between gap-6">
              <div className="space-y-3">
                <div className="flex flex-wrap items-baseline gap-6">
                  <div className="space-y-1">
                    <BrandWordmark sizePx={18} />
                    <p className="text-xs" style={{ color: "var(--rz-text-muted)" }}>
                      Nav size (18px)
                    </p>
                  </div>
                  <div className="space-y-1">
                    <BrandWordmark sizePx={28} />
                    <p className="text-xs" style={{ color: "var(--rz-text-muted)" }}>
                      Header (28px)
                    </p>
                  </div>
                  <div className="space-y-1">
                    <BrandWordmark sizePx={42} />
                    <p className="text-xs" style={{ color: "var(--rz-text-muted)" }}>
                      Display (42px)
                    </p>
                  </div>
                </div>
                <p className="text-xs" style={{ color: "var(--rz-text-muted)" }}>
                  Tagline: <strong>For exams and everyday</strong>
                </p>
              </div>
              <div className="flex items-center gap-4">
                <div className="text-center">
                  <img
                    src="/favicon.svg"
                    alt="Rumzhi favicon preview"
                    width={48}
                    height={48}
                    className="mx-auto rounded-xl"
                  />
                  <span className="mt-1 block text-xs" style={{ color: "var(--rz-text-muted)" }}>
                    favicon.svg
                  </span>
                </div>
                <div className="text-center">
                  <img
                    src="/app-icon.svg"
                    alt="Rumzhi app icon preview"
                    width={48}
                    height={48}
                    className="mx-auto rounded-xl"
                  />
                  <span className="mt-1 block text-xs" style={{ color: "var(--rz-text-muted)" }}>
                    app-icon.svg
                  </span>
                </div>
              </div>
            </Card>
          </section>

          <section className="space-y-4">
            <h2 className="text-lg font-bold">Color tokens</h2>
            <div className="space-y-4">
              {SWATCH_GROUPS.map((group) => (
                <div key={group.label} className="space-y-2">
                  <h3
                    className="text-xs font-semibold uppercase tracking-wider"
                    style={{ color: "var(--rz-text-muted)" }}
                  >
                    {group.label}
                  </h3>
                  <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 md:grid-cols-6">
                    {group.items.map((item) => (
                      <div
                        key={item.varName}
                        className="rounded-xl border p-2.5"
                        style={{
                          backgroundColor: "var(--rz-surface)",
                          borderColor: "var(--rz-border)",
                        }}
                      >
                        <div
                          className="h-10 w-full rounded-lg border"
                          style={{
                            backgroundColor: `var(${item.varName})`,
                            borderColor: "var(--rz-border)",
                          }}
                        />
                        <p className="mt-2 text-xs font-semibold">{item.name}</p>
                        <p
                          className="text-[11px]"
                          style={{
                            color: "var(--rz-text-muted)",
                            fontFamily: "var(--rz-font-mono)",
                          }}
                        >
                          {item.varName}
                        </p>
                      </div>
                    ))}
                  </div>
                </div>
              ))}
            </div>
          </section>

          <section className="space-y-4">
            <h2 className="text-lg font-bold">Buttons, badges &amp; tooltip</h2>
            <Card className="space-y-5">
              <div className="flex flex-wrap items-center gap-3">
                <Button variant="primary">Primary action</Button>
                <Button variant="secondary">Secondary</Button>
                <Button variant="ghost">Ghost</Button>
                <Button variant="danger">Danger</Button>
                <Button variant="primary" disabled>
                  Disabled
                </Button>
                <IconButton label="Information">
                  <svg
                    width="16"
                    height="16"
                    viewBox="0 0 24 24"
                    fill="none"
                    stroke="currentColor"
                    strokeWidth="2"
                    strokeLinecap="round"
                    strokeLinejoin="round"
                    aria-hidden="true"
                  >
                    <circle cx="12" cy="12" r="10" />
                    <path d="M12 16v-4M12 8h.01" />
                  </svg>
                </IconButton>
                <Tooltip content="Practice estimate, not an official score">
                  <Button variant="secondary" size="sm">
                    Hover or focus for hint
                  </Button>
                </Tooltip>
              </div>
              <div className="flex flex-wrap gap-2">
                <Badge tone="brand">Goethe-Zertifikat A2</Badge>
                <Badge tone="lesen">Lesen</Badge>
                <Badge tone="hoeren">Hören</Badge>
                <Badge tone="schreiben">Schreiben</Badge>
                <Badge tone="sprechen">Sprechen</Badge>
                <Badge tone="mock">Mock Exams</Badge>
                <Badge tone="sim">Simulations</Badge>
                <Badge tone="success">Ready</Badge>
                <Badge tone="warning">Coming soon</Badge>
                <Badge tone="danger">Needs fix</Badge>
              </div>
            </Card>
          </section>

          <section className="space-y-4">
            <h2 className="text-lg font-bold">Radix Tabs, Select &amp; Dialog</h2>
            <Card className="space-y-6">
              <Tabs
                ariaLabel="Exam modules"
                items={[
                  {
                    value: "lesen",
                    label: "Lesen",
                    content: (
                      <p className="text-sm" style={{ color: "var(--rz-text-muted)" }}>
                        Reading tasks across articles, notices, emails, and short advertisements.
                      </p>
                    ),
                  },
                  {
                    value: "hoeren",
                    label: "Hören",
                    content: (
                      <p className="text-sm" style={{ color: "var(--rz-text-muted)" }}>
                        Listening comprehension with authentic play limits per part.
                      </p>
                    ),
                  },
                  {
                    value: "schreiben",
                    label: "Schreiben",
                    content: (
                      <p className="text-sm" style={{ color: "var(--rz-text-muted)" }}>
                        Short informal messages and semi-formal emails with structured feedback.
                      </p>
                    ),
                  },
                  {
                    value: "sprechen",
                    label: "Sprechen",
                    content: (
                      <p className="text-sm" style={{ color: "var(--rz-text-muted)" }}>
                        Paired speaking session with live transcript and text fallback.
                      </p>
                    ),
                  },
                ]}
              />

              <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                <Select
                  label="Exam profile"
                  value={selectVal}
                  onValueChange={setSelectVal}
                  options={[
                    { value: "de-goethe-a2", label: "German · Goethe-Zertifikat · A2" },
                    {
                      value: "de-goethe-b1",
                      label: "German · Goethe-Zertifikat · B1",
                      disabled: true,
                      badge: "Coming soon",
                    },
                    {
                      value: "en-ielts",
                      label: "English · IELTS · Academic",
                      disabled: true,
                      badge: "Coming soon",
                    },
                  ]}
                />
                <div className="flex items-end">
                  <Dialog
                    open={dialogOpen}
                    onOpenChange={setDialogOpen}
                    title="End this exam session?"
                    description="Your transcript so far will be saved and a practice feedback summary will be prepared."
                    trigger={<Button variant="danger">Open confirmation dialog</Button>}
                  >
                    <div className="flex justify-end gap-2">
                      <Button variant="secondary" onClick={() => setDialogOpen(false)}>
                        Cancel
                      </Button>
                      <Button variant="primary" onClick={() => setDialogOpen(false)}>
                        End session
                      </Button>
                    </div>
                  </Dialog>
                </div>
              </div>
            </Card>
          </section>

          <section className="space-y-4">
            <h2 className="text-lg font-bold">Form inputs, feedback &amp; data</h2>
            <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
              <Card className="space-y-4">
                <Input label="Display name" placeholder="Enter display name" />
                <Textarea
                  label="Draft response"
                  placeholder="Write your message here"
                  hint="Word count guidance appears below the field."
                />
                <ProgressBar value={0} max={20} label="Example empty progress bar" />
              </Card>
              <Card className="space-y-4">
                {toastVisible ? (
                  <Toast
                    tone="success"
                    title="Draft saved"
                    description="All changes are stored locally in your active session."
                    onDismiss={() => setToastVisible(false)}
                  />
                ) : (
                  <Button variant="secondary" onClick={() => setToastVisible(true)}>
                    Show toast
                  </Button>
                )}
                <div className="space-y-2">
                  <Skeleton height={18} width="60%" />
                  <Skeleton height={14} width="90%" />
                </div>
                <EmptyState
                  title="No sessions yet"
                  description="Start a practice session to see your results here."
                />
                <ErrorState message="Could not reach the backend service right now." />
              </Card>
            </div>
            <Table
              caption="Exam module format overview"
              rowKey={(r) => r.id}
              rows={MODULE_ROWS}
              columns={[
                {
                  key: "module",
                  header: "Module",
                  render: (r) => <Badge tone={r.tone}>{r.module}</Badge>,
                },
                {
                  key: "structure",
                  header: "Structure",
                  render: (r) => (
                    <span style={{ fontFamily: "var(--rz-font-mono)" }}>
                      {r.structure}
                    </span>
                  ),
                },
              ]}
            />
          </section>

          <footer
            className="border-t pt-4 text-xs"
            style={{
              borderColor: "var(--rz-border)",
              color: "var(--rz-text-muted)",
            }}
          >
            Practice estimate only, not an official result. Not affiliated with
            Goethe-Institut or telc.
          </footer>
        </div>
      </div>
    </TooltipProvider>
  );
}
