import { useEffect, useState } from "react";
import type { ModuleSetSummary, ModulesResponse, PublicExamProfile } from "../lib/ws";
import {
  Badge,
  Button,
  Card,
  Dialog,
  ErrorState,
  Select,
  Skeleton,
  type BadgeTone,
} from "./ui";

interface OverviewResponse {
  completed_counts: Record<string, number>;
  latest_scaled_scores: Record<string, number | null>;
  unreviewed_mistakes: number;
  has_history?: boolean;
  continue_session?: {
    kind: string;
    id: string;
    title: string;
    link: string;
  } | null;
  last_score?: {
    module: string;
    score: number;
    max_score: number;
  } | null;
  recommended_next?: {
    kind: string;
    module?: string;
    title: string;
    description: string;
    link: string;
  } | null;
}

interface LobbyProps {
  displayName: string;
  profileId: string;
  profile?: PublicExamProfile | null;
  profileLabel?: string;
  onStartExam: () => void;
  onStartAttempt: (
    module: "lesen" | "hoeren" | "schreiben",
    setId: string | null,
    mode: "practice" | "exam",
  ) => Promise<void>;
  onStartMock: () => Promise<void>;
  onOpenDashboard: () => void;
  onOpenHistory: () => void;
  onOpenMocks?: () => void;
  onOpenSimulations?: () => void;
  onNavigate?: (path: string) => void;
}

function toneForModule(moduleKey: string, moduleType?: string | null): BadgeTone {
  if (
    moduleType === "reading" ||
    moduleType === "listening" ||
    moduleType === "writing" ||
    moduleType === "speaking"
  ) {
    return moduleType;
  }
  if (
    moduleKey === "lesen" ||
    moduleKey === "hoeren" ||
    moduleKey === "schreiben" ||
    moduleKey === "sprechen"
  ) {
    return moduleKey;
  }
  return "brand";
}

function isWrittenModule(key: string): key is "lesen" | "hoeren" | "schreiben" {
  return key === "lesen" || key === "hoeren" || key === "schreiben";
}

export function Lobby({
  displayName,
  profileId,
  profile = null,
  profileLabel = "Active Exam Profile",
  onStartExam,
  onStartAttempt,
  onOpenDashboard,
  onOpenMocks,
  onOpenSimulations,
  onNavigate,
}: LobbyProps) {
  const [setsByModule, setSetsByModule] = useState<Record<string, ModuleSetSummary[]>>({});
  const [allowUnapproved, setAllowUnapproved] = useState(false);
  const [modulesLoading, setModulesLoading] = useState(true);
  const [modulesError, setModulesError] = useState<string | null>(null);
  const [overview, setOverview] = useState<OverviewResponse | null>(null);
  const [streakDays, setStreakDays] = useState<number | null>(null);

  // Module Practice Dialog state (practice mode only on Home).
  const [dialogModule, setDialogModule] = useState<"lesen" | "hoeren" | "schreiben" | null>(
    null,
  );
  const [selectedSetId, setSelectedSetId] = useState("random");
  const [starting, setStarting] = useState(false);
  const [startError, setStartError] = useState<string | null>(null);

  useEffect(() => {
    const controller = new AbortController();
    const qs = `?profile=${encodeURIComponent(profileId)}`;
    Promise.all([
      fetch(`/api/modules${qs}`, {
        signal: controller.signal,
        credentials: "include",
      }).then(async (res) => {
        if (!res.ok) {
          throw new Error("Could not load available modules.");
        }
        return (await res.json()) as ModulesResponse;
      }),
      fetch(`/api/overview${qs}`, {
        signal: controller.signal,
        credentials: "include",
      })
        .then(async (res) =>
          res.ok ? ((await res.json()) as OverviewResponse) : null,
        )
        .catch(() => null),
      fetch(`/api/progress${qs}`, {
        signal: controller.signal,
        credentials: "include",
      })
        .then(async (res) =>
          res.ok
            ? ((await res.json()) as {
                streak?: { current_streak_days?: number };
              })
            : null,
        )
        .catch(() => null),
    ])
      .then(([modData, overviewData, progressData]) => {
        setSetsByModule({
          lesen: modData.modules.lesen ?? [],
          hoeren: modData.modules.hoeren ?? [],
          schreiben: modData.modules.schreiben ?? [],
        });
        setAllowUnapproved(Boolean(modData.allow_unapproved));
        setModulesError(null);
        if (overviewData) {
          setOverview(overviewData);
        }
        if (progressData?.streak?.current_streak_days !== undefined) {
          setStreakDays(progressData.streak.current_streak_days);
        }
      })
      .catch((err: unknown) => {
        if (err instanceof DOMException && err.name === "AbortError") {
          return;
        }
        setModulesError(
          err instanceof Error
            ? err.message
            : "Could not load available modules.",
        );
      })
      .finally(() => {
        setModulesLoading(false);
      });

    return () => controller.abort();
  }, [profileId]);

  const enabledModules = profile
    ? Object.entries(profile.modules).filter(([, spec]) => spec.enabled)
    : [];
  const hasHistory = Boolean(overview?.has_history);
  const unreviewedMistakes = overview?.unreviewed_mistakes ?? 0;
  const lastScoreText = overview?.last_score
    ? `${overview.last_score.score}/${overview.last_score.max_score}`
    : "—";

  const dialogSpec = dialogModule ? profile?.modules[dialogModule] : null;
  const dialogSets = dialogModule ? setsByModule[dialogModule] ?? [] : [];
  const dialogHasPlayable = dialogSets.some(
    (s) => allowUnapproved || s.approved_items > 0,
  );

  function openModuleDialog(mod: "lesen" | "hoeren" | "schreiben") {
    setSelectedSetId("random");
    setStartError(null);
    setDialogModule(mod);
  }

  async function handleStartPractice() {
    if (!dialogModule) return;
    setStarting(true);
    setStartError(null);
    try {
      await onStartAttempt(
        dialogModule,
        selectedSetId === "random" ? null : selectedSetId,
        "practice",
      );
      setDialogModule(null);
    } catch (err) {
      setStartError(
        err instanceof Error ? err.message : "Could not start practice session.",
      );
    } finally {
      setStarting(false);
    }
  }

  const go = (path: string) => {
    if (onNavigate) {
      onNavigate(path);
    } else if (path === "/dashboard") {
      onOpenDashboard();
    } else if (path === "/mocks" && onOpenMocks) {
      onOpenMocks();
    } else if (path === "/simulations" && onOpenSimulations) {
      onOpenSimulations();
    }
  };

  return (
    <section aria-labelledby="home-heading" className="rz-enter space-y-6">
      {/* Header with active-exam chip and conditional greeting */}
      <div className="space-y-2">
        <Badge tone="brand">{profileLabel}</Badge>
        <h2
          id="home-heading"
          className="text-2xl font-bold tracking-tight sm:text-3xl"
          style={{ color: "var(--rz-ink)" }}
        >
          {hasHistory
            ? `Welcome back, ${displayName}`
            : `Welcome, ${displayName}`}
        </h2>
      </div>

      {/* One-line progress strip linking to Dashboard */}
      <button
        type="button"
        onClick={onOpenDashboard}
        className="rz-card flex w-full flex-wrap items-center justify-between gap-3 px-5 py-3.5 text-left text-sm transition-colors"
      >
        <div className="flex flex-wrap items-center gap-x-6 gap-y-1">
          <span>
            <span style={{ color: "var(--rz-text-muted)" }}>Streak: </span>
            <strong
              style={{
                color: "var(--rz-ink)",
                fontFamily: "var(--rz-font-mono)",
              }}
            >
              {streakDays !== null ? `${streakDays}d` : "—"}
            </strong>
          </span>
          <span>
            <span style={{ color: "var(--rz-text-muted)" }}>Last score: </span>
            <strong
              style={{
                color: "var(--rz-ink)",
                fontFamily: "var(--rz-font-mono)",
              }}
            >
              {lastScoreText}
            </strong>
          </span>
          <span>
            <span style={{ color: "var(--rz-text-muted)" }}>Mistakes due: </span>
            <strong
              style={{
                color: "var(--rz-ink)",
                fontFamily: "var(--rz-font-mono)",
              }}
            >
              {overview ? unreviewedMistakes : "—"}
            </strong>
          </span>
        </div>
        <span
          className="text-xs font-semibold"
          style={{ color: "var(--rz-brand-text)" }}
        >
          View Dashboard →
        </span>
      </button>

      {/* Continue (only if unfinished session exists) + Recommended next */}
      <div
        className={`grid grid-cols-1 gap-4 ${
          overview?.continue_session ? "md:grid-cols-2" : ""
        }`}
      >
        {overview?.continue_session && (
          <Card accent="brand" className="flex flex-wrap items-center justify-between gap-3">
            <div className="space-y-1">
              <Badge tone="brand">Continue where you left off</Badge>
              <h3 className="text-base font-bold" style={{ color: "var(--rz-ink)" }}>
                {overview.continue_session.title}
              </h3>
            </div>
            <Button
              variant="primary"
              size="sm"
              onClick={() => go(overview.continue_session!.link)}
            >
              Resume
            </Button>
          </Card>
        )}

        {overview?.recommended_next && (
          <Card className="flex flex-wrap items-center justify-between gap-3">
            <div className="space-y-1">
              <Badge tone="neutral">Recommended next</Badge>
              <h3 className="text-base font-bold" style={{ color: "var(--rz-ink)" }}>
                {overview.recommended_next.title}
              </h3>
              <p className="text-xs" style={{ color: "var(--rz-text-muted)" }}>
                {overview.recommended_next.description}
              </p>
            </div>
            <Button
              variant="secondary"
              size="sm"
              onClick={() => {
                const rec = overview.recommended_next!;
                if (rec.kind === "mistakes") {
                  onOpenDashboard();
                } else if (rec.module && isWrittenModule(rec.module)) {
                  openModuleDialog(rec.module);
                } else {
                  onStartExam();
                }
              }}
            >
              Start
            </Button>
          </Card>
        )}
      </div>

      {modulesError && <ErrorState message={modulesError} />}

      {/* One card per module of the active profile (practice mode only) */}
      <div className="grid grid-cols-1 gap-4 md:grid-cols-2 2xl:grid-cols-4">
        {modulesLoading &&
          [1, 2, 3, 4].map((n) => (
            <Card key={n} className="space-y-3">
              <Skeleton height={20} width="60%" />
              <Skeleton height={14} width="90%" />
              <Skeleton height={40} />
            </Card>
          ))}

        {!modulesLoading &&
          enabledModules.map(([key, spec]) => {
            const tone = toneForModule(key, spec.type);
            const title = spec.display_name || spec.label;
            const meta =
              spec.type === "speaking"
                ? `~${spec.timer_minutes}m · Practice`
                : `${spec.parts} parts · ${spec.expected_items} items`;
            return (
              <button
                key={key}
                type="button"
                onClick={() => {
                  if (isWrittenModule(key)) {
                    openModuleDialog(key);
                  } else {
                    onStartExam();
                  }
                }}
                className="rz-card rz-skill-card flex flex-col justify-between p-5 text-left"
                style={{
                  borderTopWidth: 4,
                  borderTopColor: `var(--rz-${tone})`,
                }}
              >
                <div className="w-full space-y-2">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <h3 className="text-base font-bold" style={{ color: "var(--rz-ink)" }}>
                      {title}
                    </h3>
                    <Badge tone={tone}>{meta}</Badge>
                  </div>
                  <p className="text-sm" style={{ color: "var(--rz-text-muted)" }}>
                    {spec.description || "Practice mode from the active exam profile."}
                  </p>
                </div>
                <span
                  className="mt-4 inline-flex text-xs font-semibold"
                  style={{ color: "var(--rz-brand-text)" }}
                >
                  Open practice →
                </span>
              </button>
            );
          })}
      </div>

      {/* Mock Exams & Simulations cards */}
      <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
        <div
          className="rz-card flex flex-wrap items-center justify-between gap-4 p-5"
          style={{
            backgroundColor: "var(--rz-mock-bg)",
            borderColor: "var(--rz-mock-border)",
          }}
        >
          <div className="space-y-1">
            <Badge tone="mock">
              Mock Exams · {profile?.scoring.total_max ?? 100} pts
            </Badge>
            <h3 className="text-base font-bold" style={{ color: "var(--rz-ink)" }}>
              Mock Exams
            </h3>
            <p className="text-xs" style={{ color: "var(--rz-text-secondary)" }}>
              Full timed mock exams or single-module exam rehearsals.
            </p>
          </div>
          <Button
            variant="secondary"
            size="sm"
            onClick={() => (onOpenMocks ? onOpenMocks() : go("/mocks"))}
          >
            Open Mock Exams
          </Button>
        </div>

        <div
          className="rz-card flex flex-wrap items-center justify-between gap-4 p-5"
          style={{
            backgroundColor: "var(--rz-sim-bg)",
            borderColor: "var(--rz-sim-border)",
          }}
        >
          <div className="space-y-1">
            <Badge tone="sim">Simulations · Ungraded</Badge>
            <h3 className="text-base font-bold" style={{ color: "var(--rz-ink)" }}>
              Simulations
            </h3>
            <p className="text-xs" style={{ color: "var(--rz-text-secondary)" }}>
              Everyday speaking practice with goals and hint phrases.
            </p>
          </div>
          <Button
            variant="secondary"
            size="sm"
            onClick={() =>
              onOpenSimulations ? onOpenSimulations() : go("/simulations")
            }
          >
            Explore
          </Button>
        </div>
      </div>

      {/* Radix Dialog for choosing a set (practice mode only) */}
      <Dialog
        open={dialogModule !== null}
        onOpenChange={(open) => {
          if (!open) setDialogModule(null);
        }}
        title={
          dialogSpec
            ? `Practise ${dialogSpec.display_name || dialogSpec.label}`
            : "Start practice"
        }
        description="Choose a set to begin an untimed practice session."
      >
        <div className="space-y-4">
          <Select
            label="Set"
            value={selectedSetId}
            onValueChange={setSelectedSetId}
            disabled={!dialogHasPlayable || starting}
            options={[
              { value: "random", label: "Random full set" },
              ...dialogSets.map((s) => {
                const playable = allowUnapproved || s.approved_items > 0;
                return {
                  value: s.set_id,
                  label: `${s.set_id} (${s.approved_items}/${s.expected_items}${
                    s.complete ? " ready" : " approved"
                  }${allowUnapproved ? ", dev" : ""})`,
                  disabled: !playable,
                };
              }),
            ]}
          />

          {!dialogHasPlayable && (
            <p
              className="rounded-xl border px-3 py-2 text-xs"
              style={{
                backgroundColor: "var(--rz-warning-bg)",
                borderColor: "var(--rz-warning-border)",
                color: "var(--rz-warning)",
              }}
            >
              No approved sets are available yet for this module.
            </p>
          )}

          {startError && <ErrorState message={startError} />}

          <div className="flex flex-wrap justify-end gap-2">
            <Button
              variant="ghost"
              disabled={starting}
              onClick={() => setDialogModule(null)}
            >
              Cancel
            </Button>
            <Button
              variant="primary"
              disabled={!dialogHasPlayable || starting}
              onClick={() => void handleStartPractice()}
            >
              {starting ? "Starting..." : "Start practice"}
            </Button>
          </div>
        </div>
      </Dialog>
    </section>
  );
}
