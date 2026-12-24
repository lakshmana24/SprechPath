import { useEffect, useState } from "react";
import type { ModuleSetSummary, ModulesResponse } from "../lib/ws";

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
  onStartExam: () => void;
  onStartAttempt: (
    module: "lesen" | "hoeren" | "schreiben",
    setId: string | null,
    mode: "practice" | "exam",
  ) => Promise<void>;
  onStartMock: () => Promise<void>;
  onOpenDashboard: () => void;
  onOpenHistory: () => void;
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
  const [selectedSetId, setSelectedSetId] = useState("");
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
      await onStartAttempt(module, selectedSetId || null, mode);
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

  const accentMap: Record<
    "lesen" | "hoeren" | "schreiben",
    { card: string; badge: string }
  > = {
    lesen: {
      card: "border-slate-200 border-t-4 border-t-sky-500",
      badge: "border-sky-200 bg-sky-50 text-sky-900",
    },
    hoeren: {
      card: "border-slate-200 border-t-4 border-t-teal-500",
      badge: "border-teal-200 bg-teal-50 text-teal-900",
    },
    schreiben: {
      card: "border-slate-200 border-t-4 border-t-amber-500",
      badge: "border-amber-200 bg-amber-50 text-amber-900",
    },
  };
  const accent = accentMap[module];

  return (
    <article
      className={`rz-skill-card flex flex-col justify-between rounded-xl border bg-white p-5 shadow-sm ${accent.card}`}
    >
      <div>
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h3 className="text-base font-semibold text-slate-900">{title}</h3>
          <span
            className={`rounded-full border px-2.5 py-0.5 text-xs font-semibold ${accent.badge}`}
          >
            {badge}
          </span>
        </div>
        <p className="mt-1.5 text-sm text-slate-600">{description}</p>
      </div>

      {loading && (
        <p className="mt-4 text-xs text-slate-500">
          Loading {labelCap} sets...
        </p>
      )}

      {loadError && (
        <p
          role="alert"
          className="mt-4 rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-800"
        >
          {loadError}
        </p>
      )}

      {!loading && !loadError && (
        <div className="mt-4 space-y-3">
          <div className="grid gap-3 sm:grid-cols-2">
            <label className="block text-xs font-medium text-slate-700">
              Set
              <select
                value={selectedSetId}
                onChange={(e) => setSelectedSetId(e.target.value)}
                disabled={!hasPlayable || starting}
                className="mt-1 block w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900"
              >
                <option value="">Random full set</option>
                {sets.map((s) => {
                  const playable = allowUnapproved || s.approved_items > 0;
                  return (
                    <option
                      key={s.set_id}
                      value={s.set_id}
                      disabled={!playable}
                    >
                      {s.set_id} ({s.approved_items}/{s.expected_items}{" "}
                      {s.complete ? "ready" : "approved"}
                      {allowUnapproved ? ", dev" : ""})
                    </option>
                  );
                })}
              </select>
            </label>

            <fieldset className="text-xs font-medium text-slate-700">
              <legend>Mode</legend>
              <div className="mt-1 grid grid-cols-2 gap-2">
                <button
                  type="button"
                  aria-pressed={mode === "practice"}
                  onClick={() => setMode("practice")}
                  className={`rz-choice-btn rounded-lg border px-3 py-2 text-xs font-semibold ${mode === "practice"
                      ? "border-slate-900 bg-slate-900 text-white"
                      : "border-slate-300 bg-white text-slate-700 hover:bg-slate-50"
                    }`}
                >
                  Practice
                </button>
                <button
                  type="button"
                  aria-pressed={mode === "exam"}
                  onClick={() => setMode("exam")}
                  className={`rz-choice-btn rounded-lg border px-3 py-2 text-xs font-semibold ${mode === "exam"
                      ? "border-slate-900 bg-slate-900 text-white"
                      : "border-slate-300 bg-white text-slate-700 hover:bg-slate-50"
                    }`}
                >
                  Exam (30m)
                </button>
              </div>
            </fieldset>
          </div>

          {!hasPlayable && (
            <p className="rounded-lg border border-amber-200 bg-amber-50 px-3 py-2 text-xs text-amber-900">
              No approved {labelCap} items yet. Approve items in{" "}
              <code>exports/</code> or set{" "}
              <code>ALLOW_UNAPPROVED_CONTENT=true</code> in dev.
            </p>
          )}

          {startError && (
            <p
              role="alert"
              className="rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-800"
            >
              {startError}
            </p>
          )}

          <button
            type="button"
            disabled={!hasPlayable || starting}
            onClick={handleStartClick}
            className="rz-choice-btn w-full rounded-lg border border-slate-900 bg-white px-4 py-2.5 text-sm font-semibold text-slate-900 hover:bg-slate-100 disabled:cursor-not-allowed disabled:opacity-50"
          >
            {starting
              ? `Starting ${labelCap}...`
              : `Start ${labelCap} (${mode === "exam" ? "Exam Mode" : "Practice Mode"})`}
          </button>
        </div>
      )}
    </article>
  );
}

export function Lobby({
  displayName,
  profileId,
  onStartExam,
  onStartAttempt,
  onStartMock,
  onOpenDashboard,
  onOpenHistory,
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

  return (
    <section
      aria-labelledby="lobby-heading"
      className="rz-enter mt-6 space-y-6 rounded-xl border border-slate-200 bg-slate-50 p-4 sm:p-6"
    >
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h2 id="lobby-heading" className="text-lg font-semibold text-slate-900">
            Welcome back, {displayName}
          </h2>
          <p className="mt-1 text-sm text-slate-700">
            Take the <strong>Full A2 Mock Exam</strong> (all 4 skills, 100
            points) or practise individual modules, review reports, and study
            your Mistake Bank. Practice estimates only.
          </p>
        </div>
        <button
          type="button"
          onClick={onOpenHistory}
          className="rz-choice-btn rounded-lg border border-slate-300 bg-white px-4 py-2 text-xs font-semibold text-slate-800 hover:bg-slate-100"
        >
          Past speaking reports
        </button>
      </div>

      {/* Full Mock + Progress + Mistake Bank Strip */}
      <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
        <div className="rz-skill-card flex flex-col justify-between rounded-xl border border-indigo-200 border-t-4 border-t-indigo-600 bg-white p-4 shadow-sm">
          <div>
            <div className="flex items-center justify-between gap-2">
              <h3 className="text-sm font-semibold text-slate-900">
                Full A2 Mock Exam
              </h3>
              <span className="rounded-full border border-indigo-200 bg-indigo-50 px-2.5 py-0.5 text-[11px] font-semibold text-indigo-900">
                100 pts · Animated Stage
              </span>
            </div>
            <p className="mt-1.5 text-xs leading-relaxed text-slate-600">
              Complete Lesen + Hören + Schreiben + Sprechen (with animated
              voice-matched Examiner &amp; Partner), breaks, timers, and final
              pass check (60/100).
            </p>
            {mockError && (
              <p className="mt-2 rounded bg-rose-50 px-2 py-1 text-xs text-rose-800">
                {mockError}
              </p>
            )}
          </div>
          <button
            type="button"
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
            className="rz-choice-btn mt-3 min-h-[44px] w-full rounded-lg bg-slate-900 px-3 py-2 text-xs font-semibold text-white hover:bg-slate-800 disabled:opacity-50"
          >
            {startingMock ? "Starting mock..." : "Start Full Mock Exam"}
          </button>
        </div>

        <div className="rz-skill-card flex flex-col justify-between rounded-xl border border-emerald-200 border-t-4 border-t-emerald-600 bg-white p-4 shadow-sm">
          <div>
            <div className="flex items-center justify-between gap-2">
              <h3 className="text-sm font-semibold text-slate-900">
                Reports &amp; Progress
              </h3>
              <span className="rounded-full border border-emerald-200 bg-emerald-50 px-2.5 py-0.5 text-xs font-semibold text-emerald-900">
                {totalCompleted} completed
              </span>
            </div>
            <div className="mt-2 grid grid-cols-2 gap-1.5 text-xs text-slate-700">
              <span>
                Lesen:{" "}
                <strong>
                  {overview?.latest_scaled_scores.lesen !== null &&
                    overview?.latest_scaled_scores.lesen !== undefined
                    ? `${overview.latest_scaled_scores.lesen}/25`
                    : "—"}
                </strong>
              </span>
              <span>
                Hören:{" "}
                <strong>
                  {overview?.latest_scaled_scores.hoeren !== null &&
                    overview?.latest_scaled_scores.hoeren !== undefined
                    ? `${overview.latest_scaled_scores.hoeren}/25`
                    : "—"}
                </strong>
              </span>
              <span>
                Schreiben:{" "}
                <strong>
                  {overview?.latest_scaled_scores.schreiben !== null &&
                    overview?.latest_scaled_scores.schreiben !== undefined
                    ? `${overview.latest_scaled_scores.schreiben}/25`
                    : "—"}
                </strong>
              </span>
              <span>
                Sprechen:{" "}
                <strong>{overview?.completed_counts.sprechen ?? 0} runs</strong>
              </span>
            </div>
          </div>
          <button
            type="button"
            onClick={onOpenDashboard}
            className="mt-3 min-h-[44px] w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs font-semibold text-slate-800 hover:bg-slate-100"
          >
            Open Progress Dashboard
          </button>
        </div>

        <div className="rz-skill-card flex flex-col justify-between rounded-xl border border-amber-200 border-t-4 border-t-amber-500 bg-white p-4 shadow-sm">
          <div>
            <div className="flex items-center justify-between gap-2">
              <h3 className="text-sm font-semibold text-slate-900">
                Mistake Bank &amp; Learn
              </h3>
              <span
                className={`rounded-full border px-2.5 py-0.5 text-xs font-semibold ${(overview?.unreviewed_mistakes ?? 0) > 0
                    ? "border-amber-200 bg-amber-50 text-amber-900"
                    : "border-emerald-200 bg-emerald-50 text-emerald-900"
                  }`}
              >
                {overview?.unreviewed_mistakes ?? 0} saved
              </span>
            </div>
            <p className="mt-1.5 text-xs leading-relaxed text-slate-600">
              Incorrect items and missed writing points are logged automatically
              as flip flashcards and retry drills.
            </p>
          </div>
          <button
            type="button"
            onClick={onOpenDashboard}
            className="rz-choice-btn mt-3 min-h-[44px] w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs font-semibold text-slate-800 hover:bg-slate-100"
          >
            Review &amp; Retry Mistakes
          </button>
        </div>
      </div>

      {/* Four Skills Cards Grid */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <WrittenModuleCard
          module="lesen"
          title="Lesen (Reading · Teile 1–4)"
          badge="30m · 20 items · /25 pts"
          description="Newspaper article, notice board, private email, and matching people to ads (A–F or X)."
          sets={lesenSets}
          allowUnapproved={allowUnapproved}
          loading={modulesLoading}
          loadError={modulesError}
          onStartAttempt={onStartAttempt}
        />

        <WrittenModuleCard
          module="hoeren"
          title="Hören (Listening · Teile 1–4)"
          badge="30m · 20 items · /25 pts"
          description="Announcements (2 plays), dialogue matching a–i (1 play), short dialogues (1 play), and interview (2 plays)."
          sets={hoerenSets}
          allowUnapproved={allowUnapproved}
          loading={modulesLoading}
          loadError={modulesError}
          onStartAttempt={onStartAttempt}
        />

        <WrittenModuleCard
          module="schreiben"
          title="Schreiben (Writing · Teile 1–2)"
          badge="30m · 2 tasks · /25 pts"
          description="Informal SMS (du, 20–30w) and semi-formal email (Sie, 30–40w) with 3-point checklist & AI feedback."
          sets={schreibenSets}
          allowUnapproved={allowUnapproved}
          loading={modulesLoading}
          loadError={modulesError}
          onStartAttempt={onStartAttempt}
        />

        <article className="rz-skill-card flex flex-col justify-between rounded-xl border border-slate-200 border-t-4 border-t-violet-500 bg-white p-5 shadow-sm">
          <div>
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h3 className="text-base font-semibold text-slate-900">
                Sprechen (Speaking · Partner + Examiner)
              </h3>
              <span className="rounded-full border border-violet-200 bg-violet-50 px-2.5 py-0.5 text-xs font-semibold text-violet-900">
                ~15m · Voice + Transcript
              </span>
            </div>
            <p className="mt-1.5 text-sm text-slate-600">
              Paired speaking across Intro, Teil 1 (flip cards), Teil 2 (solo
              topic), and Teil 3 (shared planning).
            </p>
            <div className="mt-3 rounded-lg border border-violet-200 bg-violet-50 px-3 py-2 text-xs text-violet-900">
              Chrome or Edge gives live grey speech preview; typed text fallback
              is always ready inside the room.
            </div>
          </div>

          <button
            type="button"
            onClick={onStartExam}
            className="rz-choice-btn mt-4 w-full rounded-lg bg-slate-900 px-4 py-2.5 text-sm font-semibold text-white hover:bg-slate-800"
          >
            Start Sprechen Exam
          </button>
        </article>
      </div>
    </section>
  );
}
