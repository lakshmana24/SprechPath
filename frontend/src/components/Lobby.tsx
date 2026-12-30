import { useEffect, useState } from "react";
import type { ModuleSetSummary, ModulesResponse, PublicExamProfile } from "../lib/ws";
import { Badge, Button, Card, ErrorState, Select, Skeleton, Tooltip, type BadgeTone } from "./ui";

interface OverviewResponse {
  completed_counts: {
    lesen: number;
    hoeren: number;
    schreiben: number;
    sprechen: number;
  };
  latest_scaled_scores: {
    lesen: number | null;
    hoeren: number | null;
    schreiben: number | null;
  };
  unreviewed_mistakes: number;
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
  onOpenSimulations?: () => void;
}

interface WrittenModuleCardProps {
  module: "lesen" | "hoeren" | "schreiben";
  title: string;
  badge: string;
  description: string;
  sets: ModuleSetSummary[];
  allowUnapproved: boolean;
  loading: boolean;
  loadError: string | null;
  onStartAttempt: LobbyProps["onStartAttempt"];
}

const MODULE_ACCENT: Record<"lesen" | "hoeren" | "schreiben", BadgeTone> = {
  lesen: "lesen",
  hoeren: "hoeren",
  schreiben: "schreiben",
};

function WrittenModuleCard({
  module,
  title,
  badge,
  description,
  sets,
  allowUnapproved,
  loading,
  loadError,
  onStartAttempt,
}: WrittenModuleCardProps) {
  const [selectedSetId, setSelectedSetId] = useState("random");
  const [mode, setMode] = useState<"practice" | "exam">("practice");
  const [starting, setStarting] = useState(false);
  const [startError, setStartError] = useState<string | null>(null);

  const hasPlayable = sets.some((s) => allowUnapproved || s.approved_items > 0);
  const labelCap =
    module === "lesen"
      ? "Lesen"
      : module === "hoeren"
        ? "Hören"
        : "Schreiben";

  async function handleStartClick() {
    setStarting(true);
    setStartError(null);
    try {
      await onStartAttempt(
        module,
        selectedSetId === "random" ? null : selectedSetId,
        mode,
      );
    } catch (err) {
      setStartError(
        err instanceof Error
          ? err.message
          : `Could not start ${labelCap} session.`,
      );
    } finally {
      setStarting(false);
    }
  }

  const tone = MODULE_ACCENT[module];
  const selectOptions = [
    { value: "random", label: "Random full set" },
    ...sets.map((s) => {
      const playable = allowUnapproved || s.approved_items > 0;
      return {
        value: s.set_id,
        label: `${s.set_id} (${s.approved_items}/${s.expected_items}${
          s.complete ? " ready" : " approved"
        }${allowUnapproved ? ", dev" : ""})`,
        disabled: !playable,
      };
    }),
  ];

  return (
    <article
      className="rz-card rz-skill-card flex flex-col justify-between p-5"
      style={{
        borderTopWidth: 4,
        borderTopColor: `var(--rz-${tone})`,
      }}
    >
      <div>
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h3 className="text-base font-bold" style={{ color: "var(--rz-ink)" }}>
            {title}
          </h3>
          <Badge tone={tone}>{badge}</Badge>
        </div>
        <p className="mt-1.5 text-sm" style={{ color: "var(--rz-text-muted)" }}>
          {description}
        </p>
      </div>

      {loading && (
        <div className="mt-4 space-y-2">
          <Skeleton height={16} width="50%" />
          <Skeleton height={44} />
        </div>
      )}

      {loadError && (
        <div className="mt-4">
          <ErrorState message={loadError} />
        </div>
      )}

      {!loading && !loadError && (
        <div className="mt-4 space-y-3">
          <div className="grid gap-3 sm:grid-cols-2 2xl:grid-cols-1">
            <Select
              label="Set"
              value={selectedSetId}
              onValueChange={setSelectedSetId}
              disabled={!hasPlayable || starting}
              options={selectOptions}
            />

            <fieldset className="text-xs font-semibold" style={{ color: "var(--rz-text-secondary)" }}>
              <legend>Mode</legend>
              <div className="mt-1.5 grid grid-cols-2 gap-2">
                <button
                  type="button"
                  aria-pressed={mode === "practice"}
                  onClick={() => setMode("practice")}
                  className={`rz-btn rz-btn-sm ${
                    mode === "practice" ? "rz-btn-primary" : "rz-btn-secondary"
                  }`}
                >
                  Practice
                </button>
                <button
                  type="button"
                  aria-pressed={mode === "exam"}
                  onClick={() => setMode("exam")}
                  className={`rz-btn rz-btn-sm ${
                    mode === "exam" ? "rz-btn-primary" : "rz-btn-secondary"
                  }`}
                >
                  Exam (30m)
                </button>
              </div>
            </fieldset>
          </div>

          {!hasPlayable && (
            <p
              className="rounded-xl border px-3 py-2 text-xs"
              style={{
                backgroundColor: "var(--rz-warning-bg)",
                borderColor: "var(--rz-warning-border)",
                color: "var(--rz-warning)",
              }}
            >
              No approved {labelCap} items yet. Approve items or set{" "}
              <code>ALLOW_UNAPPROVED_CONTENT=true</code> in dev.
            </p>
          )}

          {startError && <ErrorState message={startError} />}

          <Button
            variant="secondary"
            disabled={!hasPlayable || starting}
            onClick={() => void handleStartClick()}
            className="w-full"
          >
            {starting
              ? `Starting ${labelCap}...`
              : `Start ${labelCap} (${mode === "exam" ? "Exam Mode" : "Practice Mode"})`}
          </Button>
        </div>
      )}
    </article>
  );
}

export function Lobby({
  displayName,
  profileId,
  profile = null,
  profileLabel = "Active Exam Profile",
  onStartExam,
  onStartAttempt,
  onStartMock,
  onOpenDashboard,
  onOpenHistory,
  onOpenSimulations,
}: LobbyProps) {
  const [lesenSets, setLesenSets] = useState<ModuleSetSummary[]>([]);
  const [hoerenSets, setHoerenSets] = useState<ModuleSetSummary[]>([]);
  const [schreibenSets, setSchreibenSets] = useState<ModuleSetSummary[]>([]);
  const [allowUnapproved, setAllowUnapproved] = useState(false);
  const [modulesLoading, setModulesLoading] = useState(true);
  const [modulesError, setModulesError] = useState<string | null>(null);
  const [overview, setOverview] = useState<OverviewResponse | null>(null);
  const [startingMock, setStartingMock] = useState(false);
  const [mockError, setMockError] = useState<string | null>(null);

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
    ])
      .then(([modData, overviewData]) => {
        setLesenSets(modData.modules.lesen ?? []);
        setHoerenSets(modData.modules.hoeren ?? []);
        setSchreibenSets(modData.modules.schreiben ?? []);
        setAllowUnapproved(Boolean(modData.allow_unapproved));
        setModulesError(null);
        if (overviewData) {
          setOverview(overviewData);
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

  const totalCompleted = overview
    ? overview.completed_counts.lesen +
      overview.completed_counts.hoeren +
      overview.completed_counts.schreiben +
      overview.completed_counts.sprechen
    : 0;
  const unreviewedMistakes = overview?.unreviewed_mistakes ?? 0;

  return (
    <section aria-labelledby="lobby-heading" className="rz-enter space-y-6">
      {/* Warm Studio Hero */}
      <Card className="p-6 sm:p-7">
        <div className="grid grid-cols-1 items-center gap-6 lg:grid-cols-[1.5fr_1fr]">
          <div className="space-y-3">
            <Badge tone="brand">{profileLabel}</Badge>
            <h2
              id="lobby-heading"
              className="text-2xl font-bold tracking-tight sm:text-3xl"
              style={{ color: "var(--rz-ink)" }}
            >
              Welcome back, {displayName}
            </h2>
            <p className="max-w-2xl text-sm" style={{ color: "var(--rz-text-muted)" }}>
              For exams and everyday. Sit a full 4-module mock exam or practise
              individual skills at your own pace.
            </p>
            <div className="flex flex-wrap gap-2.5 pt-1">
              <Button
                variant="primary"
                disabled={startingMock || modulesLoading}
                onClick={() => {
                  setMockError(null);
                  setStartingMock(true);
                  void onStartMock()
                    .catch((err: unknown) => {
                      setMockError(
                        err instanceof Error
                          ? err.message
                          : "Could not start full mock exam.",
                      );
                    })
                    .finally(() => {
                      setStartingMock(false);
                    });
                }}
              >
                {startingMock ? "Starting mock..." : "Start Full Mock Exam"}
              </Button>
              <Button variant="secondary" onClick={onOpenHistory}>
                Past speaking reports
              </Button>
            </div>
            {mockError && <ErrorState message={mockError} />}
          </div>

          {/* Live progress summary (no fake data) */}
          <div
            className="space-y-3 rounded-2xl border p-4"
            style={{
              backgroundColor: "var(--rz-surface-subtle)",
              borderColor: "var(--rz-border)",
            }}
          >
            <div className="flex items-center justify-between gap-2">
              <span
                className="text-xs font-semibold uppercase tracking-wide"
                style={{ color: "var(--rz-text-muted)" }}
              >
                Your snapshot
              </span>
              <Tooltip content="Practice estimate, not an official score">
                <button
                  type="button"
                  className="rounded-full border px-2 py-0.5 text-[11px] font-semibold"
                  style={{
                    minHeight: 28,
                    backgroundColor: "var(--rz-surface)",
                    borderColor: "var(--rz-border)",
                    color: "var(--rz-text-muted)",
                  }}
                >
                  Estimate info
                </button>
              </Tooltip>
            </div>
            <div className="grid grid-cols-2 gap-3 text-xs">
              <div>
                <span style={{ color: "var(--rz-text-muted)" }}>Completed</span>
                <p
                  className="mt-0.5 text-lg font-bold"
                  style={{
                    color: "var(--rz-ink)",
                    fontFamily: "var(--rz-font-mono)",
                  }}
                >
                  {overview ? totalCompleted : "—"}
                </p>
              </div>
              <div>
                <span style={{ color: "var(--rz-text-muted)" }}>Mistake bank</span>
                <p
                  className="mt-0.5 text-lg font-bold"
                  style={{
                    color: "var(--rz-ink)",
                    fontFamily: "var(--rz-font-mono)",
                  }}
                >
                  {overview ? unreviewedMistakes : "—"}
                </p>
              </div>
              <div>
                <span style={{ color: "var(--rz-text-muted)" }}>Lesen</span>
                <p className="font-semibold" style={{ fontFamily: "var(--rz-font-mono)" }}>
                  {overview?.latest_scaled_scores.lesen !== null &&
                  overview?.latest_scaled_scores.lesen !== undefined
                    ? `${overview.latest_scaled_scores.lesen}/25`
                    : "—"}
                </p>
              </div>
              <div>
                <span style={{ color: "var(--rz-text-muted)" }}>Hören</span>
                <p className="font-semibold" style={{ fontFamily: "var(--rz-font-mono)" }}>
                  {overview?.latest_scaled_scores.hoeren !== null &&
                  overview?.latest_scaled_scores.hoeren !== undefined
                    ? `${overview.latest_scaled_scores.hoeren}/25`
                    : "—"}
                </p>
              </div>
            </div>
            <div className="flex flex-wrap gap-2">
              <Button variant="secondary" size="sm" onClick={onOpenDashboard}>
                Open Progress Dashboard
              </Button>
              {unreviewedMistakes > 0 && (
                <Button variant="ghost" size="sm" onClick={onOpenDashboard}>
                  Review mistakes ({unreviewedMistakes})
                </Button>
              )}
            </div>
          </div>
        </div>
      </Card>

      {/* Four Skills Grid */}
      <div className="grid grid-cols-1 gap-4 md:grid-cols-2 2xl:grid-cols-4">
        <WrittenModuleCard
          module="lesen"
          title={
            profile?.modules.lesen
              ? `${profile.modules.lesen.display_name || profile.modules.lesen.label} (Parts 1–${profile.modules.lesen.parts})`
              : "Reading"
          }
          badge={
            profile?.modules.lesen
              ? `${profile.modules.lesen.timer_minutes}m · ${profile.modules.lesen.expected_items} items · /${profile.modules.lesen.max_scaled} pts`
              : "30m · /25 pts"
          }
          description={
            profile?.modules.lesen?.description ||
            "Timed or untimed reading tasks from the active exam profile."
          }
          sets={lesenSets}
          allowUnapproved={allowUnapproved}
          loading={modulesLoading}
          loadError={modulesError}
          onStartAttempt={onStartAttempt}
        />

        <WrittenModuleCard
          module="hoeren"
          title={
            profile?.modules.hoeren
              ? `${profile.modules.hoeren.display_name || profile.modules.hoeren.label} (Parts 1–${profile.modules.hoeren.parts})`
              : "Listening"
          }
          badge={
            profile?.modules.hoeren
              ? `${profile.modules.hoeren.timer_minutes}m · ${profile.modules.hoeren.expected_items} items · /${profile.modules.hoeren.max_scaled} pts`
              : "30m · /25 pts"
          }
          description={
            profile?.modules.hoeren?.description ||
            "Listening clips with exam-mode play limits from the active profile."
          }
          sets={hoerenSets}
          allowUnapproved={allowUnapproved}
          loading={modulesLoading}
          loadError={modulesError}
          onStartAttempt={onStartAttempt}
        />

        <WrittenModuleCard
          module="schreiben"
          title={
            profile?.modules.schreiben
              ? `${profile.modules.schreiben.display_name || profile.modules.schreiben.label} (Parts 1–${profile.modules.schreiben.parts})`
              : "Writing"
          }
          badge={
            profile?.modules.schreiben
              ? `${profile.modules.schreiben.timer_minutes}m · ${profile.modules.schreiben.expected_items} tasks · /${profile.modules.schreiben.max_scaled} pts`
              : "30m · /25 pts"
          }
          description={
            profile?.modules.schreiben?.description ||
            "Guided writing tasks with deterministic checks and rubric feedback."
          }
          sets={schreibenSets}
          allowUnapproved={allowUnapproved}
          loading={modulesLoading}
          loadError={modulesError}
          onStartAttempt={onStartAttempt}
        />

        <article
          className="rz-card rz-skill-card flex flex-col justify-between p-5"
          style={{
            borderTopWidth: 4,
            borderTopColor: "var(--rz-sprechen)",
          }}
        >
          <div>
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h3 className="text-base font-bold" style={{ color: "var(--rz-ink)" }}>
                {profile?.modules.sprechen
                  ? `${profile.modules.sprechen.display_name || profile.modules.sprechen.label} (Speaking)`
                  : "Speaking"}
              </h3>
              <Badge tone="sprechen">
                ~{profile?.modules.sprechen?.timer_minutes ?? 15}m · Voice + Transcript
              </Badge>
            </div>
            <p className="mt-1.5 text-sm" style={{ color: "var(--rz-text-muted)" }}>
              {profile?.modules.sprechen?.description ||
                "Paired speaking practice with live transcript and typed fallback."}
            </p>
            <div
              className="mt-3 rounded-xl border px-3 py-2 text-xs"
              style={{
                backgroundColor: "var(--rz-sprechen-bg)",
                borderColor: "var(--rz-sprechen-border)",
                color: "var(--rz-sprechen)",
              }}
            >
              Chrome or Edge gives live speech preview; typed text fallback is
              always ready inside the room.
            </div>
          </div>

          <Button variant="primary" onClick={onStartExam} className="mt-4 w-full">
            Start Sprechen Exam
          </Button>
        </article>
      </div>

      {/* Bottom Pair: Mock Exams & Simulations */}
      <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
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
              Everyday Situations
            </h3>
            <p className="text-xs" style={{ color: "var(--rz-text-secondary)" }}>
              Real-life speaking practice with goals and optional hint phrases.
            </p>
          </div>
          {onOpenSimulations && (
            <Button variant="secondary" size="sm" onClick={onOpenSimulations}>
              Explore
            </Button>
          )}
        </div>

        <div
          className="rz-card flex flex-wrap items-center justify-between gap-4 p-5"
          style={{
            backgroundColor: "var(--rz-mock-bg)",
            borderColor: "var(--rz-mock-border)",
          }}
        >
          <div className="space-y-1">
            <Badge tone="mock">Mock Exams · 100 pts</Badge>
            <h3 className="text-base font-bold" style={{ color: "var(--rz-ink)" }}>
              Full Exam Rehearsal
            </h3>
            <p className="text-xs" style={{ color: "var(--rz-text-secondary)" }}>
              Lesen, Hören, Schreiben, and Sprechen in sequence with breaks.
            </p>
          </div>
          <Button variant="secondary" size="sm" onClick={onOpenDashboard}>
            View progress
          </Button>
        </div>
      </div>
    </section>
  );
}
