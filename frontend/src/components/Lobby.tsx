import { useEffect, useState } from "react";
import type { ModuleSetSummary, ModulesResponse } from "../lib/ws";

interface LobbyProps {
  displayName: string;
  onStartExam: () => void;
  onStartAttempt: (
    module: "lesen" | "hoeren" | "schreiben",
    setId: string | null,
    mode: "practice" | "exam",
  ) => Promise<void>;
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

  return (
    <div className="rounded-xl border border-slate-200 bg-white p-5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h3 className="text-base font-semibold text-slate-900">{title}</h3>
        <span className="rounded-full bg-slate-100 px-2.5 py-0.5 text-xs font-medium text-slate-700">
          {badge}
        </span>
      </div>
      <p className="mt-1.5 text-sm text-slate-600">{description}</p>

      {loading && (
        <p className="mt-3 text-xs text-slate-500">
          Loading {labelCap} sets...
        </p>
      )}

      {loadError && (
        <p
          role="alert"
          className="mt-3 rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-800"
        >
          {loadError}
        </p>
      )}

      {!loading && !loadError && (
        <div className="mt-4 space-y-4">
          <div className="grid gap-3 sm:grid-cols-2">
            <label className="block text-xs font-medium text-slate-700">
              {labelCap} Set
              <select
                value={selectedSetId}
                onChange={(e) => setSelectedSetId(e.target.value)}
                disabled={!hasPlayable || starting}
                className="mt-1 block w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 focus:border-slate-500 focus:outline-none focus:ring-2 focus:ring-slate-400"
              >
                <option value="">Random available set</option>
                {sets.map((s) => {
                  const playable = allowUnapproved || s.approved_items > 0;
                  return (
                    <option
                      key={s.set_id}
                      value={s.set_id}
                      disabled={!playable}
                    >
                      {s.set_id} ({s.approved_items}/{s.expected_items} approved
                      {allowUnapproved ? ", dev mode" : ""})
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
                  className={`rounded-lg border px-3 py-2 text-sm font-medium transition focus:outline-none focus:ring-2 focus:ring-slate-400 ${mode === "practice"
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
                  className={`rounded-lg border px-3 py-2 text-sm font-medium transition focus:outline-none focus:ring-2 focus:ring-slate-400 ${mode === "exam"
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
              No approved {labelCap} items yet. Review the exported files in{" "}
              <code>exports/</code> and run{" "}
              <code>python -m app.tools.content approve &lt;item_id&gt;</code>{" "}
              (or set <code>ALLOW_UNAPPROVED_CONTENT=true</code> in dev).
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
            className="w-full rounded-lg border border-slate-900 bg-white px-4 py-2.5 text-sm font-semibold text-slate-900 transition hover:bg-slate-100 focus:outline-none focus:ring-2 focus:ring-slate-500 disabled:cursor-not-allowed disabled:opacity-50"
          >
            {starting
              ? `Starting ${labelCap}...`
              : `Start ${labelCap} (${mode === "exam" ? "Exam Mode" : "Practice Mode"})`}
          </button>
        </div>
      )}
    </div>
  );
}

export function Lobby({
  displayName,
  onStartExam,
  onStartAttempt,
  onOpenHistory,
}: LobbyProps) {
  const [lesenSets, setLesenSets] = useState<ModuleSetSummary[]>([]);
  const [hoerenSets, setHoerenSets] = useState<ModuleSetSummary[]>([]);
  const [schreibenSets, setSchreibenSets] = useState<ModuleSetSummary[]>([]);
  const [allowUnapproved, setAllowUnapproved] = useState(false);
  const [modulesLoading, setModulesLoading] = useState(true);
  const [modulesError, setModulesError] = useState<string | null>(null);

  useEffect(() => {
    const controller = new AbortController();
    fetch("/api/modules", {
      signal: controller.signal,
      credentials: "include",
    })
      .then(async (res) => {
        if (!res.ok) {
          throw new Error("Could not load available modules.");
        }
        return (await res.json()) as ModulesResponse;
      })
      .then((data) => {
        setLesenSets(data.modules.lesen ?? []);
        setHoerenSets(data.modules.hoeren ?? []);
        setSchreibenSets(data.modules.schreiben ?? []);
        setAllowUnapproved(Boolean(data.allow_unapproved));
        setModulesError(null);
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
  }, []);

  return (
    <section
      aria-labelledby="lobby-heading"
      className="mt-6 space-y-6 rounded-xl border border-slate-200 bg-slate-50 p-6"
    >
      <div>
        <h2 id="lobby-heading" className="text-lg font-semibold text-slate-900">
          Mock Goethe-Zertifikat A2 Practice Lobby
        </h2>
        <p className="mt-2 text-sm text-slate-700">
          Ready to practise, <span className="font-semibold">{displayName}</span>?
          Choose <strong>Sprechen</strong> (speaking), <strong>Lesen</strong>{" "}
          (reading), <strong>Hören</strong> (listening), or{" "}
          <strong>Schreiben</strong> (writing).
        </p>
      </div>

      <div className="rounded-xl border border-slate-200 bg-white p-5">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h3 className="text-base font-semibold text-slate-900">
            Sprechen (Speaking Mock Exam)
          </h3>
          <span className="rounded-full bg-slate-100 px-2.5 py-0.5 text-xs font-medium text-slate-700">
            ~15 min · Voice + Live Transcript
          </span>
        </div>

        <ol className="mt-3 space-y-2 text-sm text-slate-700">
          <li className="rounded-lg border border-slate-200 bg-slate-50 px-3.5 py-2">
            <strong>Intro:</strong> Briefly introduce yourself (name, origin,
            where you learn German).
          </li>
          <li className="rounded-lg border border-slate-200 bg-slate-50 px-3.5 py-2">
            <strong>Teil 1 — Ask &amp; Answer:</strong> Ask your partner 4
            questions from your keyword cards and answer 4 questions from theirs.
          </li>
          <li className="rounded-lg border border-slate-200 bg-slate-50 px-3.5 py-2">
            <strong>Teil 2 — Tell a Story:</strong> Speak for 30–60 seconds on one
            topic card, then answer 1–2 short examiner questions.
          </li>
          <li className="rounded-lg border border-slate-200 bg-slate-50 px-3.5 py-2">
            <strong>Teil 3 — Plan Together:</strong> Compare schedules with your
            partner and agree on a shared time.
          </li>
        </ol>

        <div className="mt-3 rounded-lg border border-sky-200 bg-sky-50 px-3.5 py-2 text-xs text-sky-900">
          <strong>Voice mode active:</strong> Speak in German after the exam
          starts. Chrome or Edge gives the best experience for live speech
          preview; typed input remains available as a fallback.
        </div>

        <div className="mt-4 flex flex-wrap gap-3">
          <button
            type="button"
            onClick={onStartExam}
            className="flex-1 rounded-lg bg-slate-900 px-4 py-2.5 text-sm font-semibold text-white transition hover:bg-slate-800 focus:outline-none focus:ring-2 focus:ring-slate-500 focus:ring-offset-2"
          >
            Start mock exam
          </button>
          <button
            type="button"
            onClick={onOpenHistory}
            className="rounded-lg border border-slate-300 bg-white px-4 py-2.5 text-sm font-medium text-slate-800 transition hover:bg-slate-100 focus:outline-none focus:ring-2 focus:ring-slate-400"
          >
            Past sessions
          </button>
        </div>
      </div>

      <WrittenModuleCard
        module="lesen"
        title="Lesen (Reading · Teile 1–4)"
        badge="30 min exam timer · 20 items (scaled × 1.25 = 25 pts)"
        description="Newspaper article, notice board, private email, and matching people to ads (A–F or X). Practice estimate only, not an official result."
        sets={lesenSets}
        allowUnapproved={allowUnapproved}
        loading={modulesLoading}
        loadError={modulesError}
        onStartAttempt={onStartAttempt}
      />

      <WrittenModuleCard
        module="hoeren"
        title="Hören (Listening · Teile 1–4)"
        badge="30 min exam timer · 20 items · strict exam play limits"
        description="Short announcements (2 plays), dialogue matching a–i (1 play), short conversations (1 play), and radio interview richtig/falsch (2 plays)."
        sets={hoerenSets}
        allowUnapproved={allowUnapproved}
        loading={modulesLoading}
        loadError={modulesError}
        onStartAttempt={onStartAttempt}
      />

      <WrittenModuleCard
        module="schreiben"
        title="Schreiben (Writing · Teile 1–2)"
        badge="30 min exam timer · SMS (20–30w) & Email (30–40w)"
        description="Informal SMS (du) and semi-formal email (Sie) with 3 content points each, live word counter, deterministic register checks, and AI feedback."
        sets={schreibenSets}
        allowUnapproved={allowUnapproved}
        loading={modulesLoading}
        loadError={modulesError}
        onStartAttempt={onStartAttempt}
      />
    </section>
  );
}
