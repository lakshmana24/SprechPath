import { useEffect, useState } from "react";
import type { ModuleSetSummary, ModulesResponse } from "../lib/ws";

interface LobbyProps {
  displayName: string;
  onStartExam: () => void;
  onStartLesen: (
    setId: string | null,
    mode: "practice" | "exam",
  ) => Promise<void>;
  onOpenHistory: () => void;
}

export function Lobby({
  displayName,
  onStartExam,
  onStartLesen,
  onOpenHistory,
}: LobbyProps) {
  const [lesenSets, setLesenSets] = useState<ModuleSetSummary[]>([]);
  const [allowUnapproved, setAllowUnapproved] = useState(false);
  const [modulesLoading, setModulesLoading] = useState(true);
  const [modulesError, setModulesError] = useState<string | null>(null);

  const [selectedSetId, setSelectedSetId] = useState<string>("");
  const [lesenMode, setLesenMode] = useState<"practice" | "exam">("practice");
  const [startingLesen, setStartingLesen] = useState(false);
  const [startError, setStartError] = useState<string | null>(null);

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

  const hasPlayableLesen = lesenSets.some(
    (s) => allowUnapproved || s.approved_items > 0,
  );

  async function handleStartLesenClick() {
    setStartingLesen(true);
    setStartError(null);
    try {
      await onStartLesen(selectedSetId || null, lesenMode);
    } catch (err) {
      setStartError(
        err instanceof Error ? err.message : "Could not start Lesen session.",
      );
    } finally {
      setStartingLesen(false);
    }
  }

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
          Choose <strong>Sprechen</strong> (speaking mock exam) or{" "}
          <strong>Lesen</strong> (reading comprehension, Teile 1–4).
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

      <div className="rounded-xl border border-slate-200 bg-white p-5">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h3 className="text-base font-semibold text-slate-900">
            Lesen (Reading · Teile 1–4)
          </h3>
          <span className="rounded-full bg-slate-100 px-2.5 py-0.5 text-xs font-medium text-slate-700">
            30 min exam timer · 20 items (scaled × 1.25 = 25 pts)
          </span>
        </div>
        <p className="mt-1.5 text-sm text-slate-600">
          Newspaper article, notice board, private email, and matching people to
          ads (A–F or X). Practice estimate only, not an official result.
        </p>

        {modulesLoading && (
          <p className="mt-3 text-xs text-slate-500">Loading Lesen sets...</p>
        )}

        {modulesError && (
          <p
            role="alert"
            className="mt-3 rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-800"
          >
            {modulesError}
          </p>
        )}

        {!modulesLoading && !modulesError && (
          <div className="mt-4 space-y-4">
            <div className="grid gap-3 sm:grid-cols-2">
              <label className="block text-xs font-medium text-slate-700">
                Reading Set
                <select
                  value={selectedSetId}
                  onChange={(e) => setSelectedSetId(e.target.value)}
                  disabled={!hasPlayableLesen || startingLesen}
                  className="mt-1 block w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 focus:border-slate-500 focus:outline-none focus:ring-2 focus:ring-slate-400"
                >
                  <option value="">Random available set</option>
                  {lesenSets.map((s) => {
                    const playable = allowUnapproved || s.approved_items > 0;
                    return (
                      <option
                        key={s.set_id}
                        value={s.set_id}
                        disabled={!playable}
                      >
                        {s.set_id} ({s.approved_items}/{s.expected_items}{" "}
                        approved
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
                    aria-pressed={lesenMode === "practice"}
                    onClick={() => setLesenMode("practice")}
                    className={`rounded-lg border px-3 py-2 text-sm font-medium transition focus:outline-none focus:ring-2 focus:ring-slate-400 ${
                      lesenMode === "practice"
                        ? "border-slate-900 bg-slate-900 text-white"
                        : "border-slate-300 bg-white text-slate-700 hover:bg-slate-50"
                    }`}
                  >
                    Practice
                  </button>
                  <button
                    type="button"
                    aria-pressed={lesenMode === "exam"}
                    onClick={() => setLesenMode("exam")}
                    className={`rounded-lg border px-3 py-2 text-sm font-medium transition focus:outline-none focus:ring-2 focus:ring-slate-400 ${
                      lesenMode === "exam"
                        ? "border-slate-900 bg-slate-900 text-white"
                        : "border-slate-300 bg-white text-slate-700 hover:bg-slate-50"
                    }`}
                  >
                    Exam (30m)
                  </button>
                </div>
              </fieldset>
            </div>

            {!hasPlayableLesen && (
              <p className="rounded-lg border border-amber-200 bg-amber-50 px-3 py-2 text-xs text-amber-900">
                No approved Lesen items yet. Review the exported files in{" "}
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
              disabled={!hasPlayableLesen || startingLesen}
              onClick={handleStartLesenClick}
              className="w-full rounded-lg border border-slate-900 bg-white px-4 py-2.5 text-sm font-semibold text-slate-900 transition hover:bg-slate-100 focus:outline-none focus:ring-2 focus:ring-slate-500 disabled:cursor-not-allowed disabled:opacity-50"
            >
              {startingLesen
                ? "Starting Lesen..."
                : `Start Lesen (${lesenMode === "exam" ? "Exam Mode" : "Practice Mode"})`}
            </button>
          </div>
        )}
      </div>
    </section>
  );
}
