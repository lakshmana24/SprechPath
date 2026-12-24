import { useCallback, useState } from "react";
import type { MockExamState, MockStage } from "../lib/ws";
import { ExamRoom } from "./ExamRoom";
import { HoerenPlayer } from "./HoerenPlayer";
import { LesenPlayer } from "./LesenPlayer";
import { SchreibenPlayer } from "./SchreibenPlayer";
import { AnimatedCounter, ProgressBar } from "./ui/MotionPrimitives";

interface MockExamRunnerProps {
  initialMock: MockExamState;
  profileId: string;
  speechRecognitionLang?: string;
  ttsVoiceLang?: string;
  onExitLobby: () => void;
  onOpenDashboard: () => void;
}

const STEPS: { key: "lesen" | "hoeren" | "schreiben" | "sprechen"; label: string; meta: string }[] = [
  { key: "lesen", label: "1. Lesen", meta: "30m · 25 pts" },
  { key: "hoeren", label: "2. Hören", meta: "30m · 25 pts" },
  { key: "schreiben", label: "3. Schreiben", meta: "30m · 25 pts" },
  { key: "sprechen", label: "4. Sprechen", meta: "~15m · 25 pts" },
];

function isStageActive(stage: MockStage, key: "lesen" | "hoeren" | "schreiben" | "sprechen"): boolean {
  if (key === "lesen") return stage === "lesen";
  if (key === "hoeren") return stage === "break_hoeren" || stage === "hoeren";
  if (key === "schreiben") return stage === "break_schreiben" || stage === "schreiben";
  return stage === "break_sprechen" || stage === "sprechen";
}

export function MockExamRunner({
  initialMock,
  profileId,
  speechRecognitionLang,
  ttsVoiceLang,
  onExitLobby,
  onOpenDashboard,
}: MockExamRunnerProps) {
  const [mockState, setMockState] = useState<MockExamState>(initialMock);
  const [sprechenStarted, setSprechenStarted] = useState(
    initialMock.stage === "sprechen",
  );
  const [advancing, setAdvancing] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [showSprechenDetails, setShowSprechenDetails] = useState(false);

  const refreshMock = useCallback(async () => {
    setError(null);
    try {
      const res = await fetch(`/api/mock/${mockState.mock_id}`, {
        credentials: "include",
      });
      if (!res.ok) {
        const body = (await res.json().catch(() => ({}))) as { detail?: string };
        throw new Error(body.detail || `HTTP ${res.status}`);
      }
      const next = (await res.json()) as MockExamState;
      setMockState(next);
      if (next.stage === "completed") {
        setSprechenStarted(false);
      }
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Could not refresh mock exam status.",
      );
    }
  }, [mockState.mock_id]);

  async function handleAdvanceNext() {
    if (advancing) {
      return;
    }
    setAdvancing(true);
    setError(null);
    try {
      const res = await fetch(`/api/mock/${mockState.mock_id}/next`, {
        method: "POST",
        credentials: "include",
      });
      if (!res.ok) {
        const body = (await res.json().catch(() => ({}))) as { detail?: string };
        throw new Error(body.detail || `HTTP ${res.status}`);
      }
      const next = (await res.json()) as MockExamState;
      setMockState(next);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Could not start the next mock module.",
      );
    } finally {
      setAdvancing(false);
    }
  }

  const statuses = mockState.module_statuses;
  const completedCount = (
    ["lesen", "hoeren", "schreiben", "sprechen"] as const
  ).filter((k) => statuses[k] === "submitted" || statuses[k] === "completed").length;

  return (
    <section aria-labelledby="mock-runner-heading" className="mt-6 space-y-5">
      <div className="rounded-xl border border-slate-200 bg-slate-50 p-4 sm:p-5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">
              Full Goethe-Zertifikat A2 Mock Exam
            </p>
            <h2
              id="mock-runner-heading"
              className="text-lg font-semibold text-slate-900"
            >
              4-Module Practice Simulation (100 Points Total)
            </h2>
          </div>
          {mockState.stage !== "completed" && (
            <span className="rounded-full border border-sky-200 bg-sky-50 px-3 py-1 text-xs font-semibold text-sky-900">
              Feedback hidden until all 4 modules finish
            </span>
          )}
        </div>

        <div className="mt-3">
          <ProgressBar
            value={completedCount}
            max={4}
            label="Mock modules completed"
          />
        </div>

        <ol className="mt-4 grid grid-cols-2 gap-2 sm:grid-cols-4">
          {STEPS.map((step) => {
            const st = statuses[step.key];
            const done = st === "submitted" || st === "completed";
            const current =
              mockState.stage !== "completed" &&
              (isStageActive(mockState.stage, step.key) ||
                (step.key === "sprechen" && sprechenStarted));
            return (
              <li
                key={step.key}
                className={`rounded-lg border px-3 py-2 text-xs ${
                  done
                    ? "border-emerald-300 bg-emerald-50 text-emerald-900"
                    : current
                      ? "border-slate-900 bg-slate-900 text-white"
                      : "border-slate-200 bg-white text-slate-600"
                }`}
              >
                <div className="font-semibold">{step.label}</div>
                <div className="mt-0.5 opacity-85">
                  {done ? "Completed" : current ? "Current stage" : step.meta}
                </div>
              </li>
            );
          })}
        </ol>
      </div>

      {error && (
        <div
          role="alert"
          className="rounded-lg border border-rose-300 bg-rose-50 px-4 py-3 text-sm text-rose-900"
        >
          {error}
        </div>
      )}

      {mockState.stage === "lesen" && mockState.active_attempt && (
        <LesenPlayer
          key={mockState.active_attempt.attempt_id}
          initialAttempt={mockState.active_attempt}
          onExitLobby={onExitLobby}
          onMockSubmitted={() => void refreshMock()}
        />
      )}

      {mockState.stage === "break_hoeren" && (
        <div className="rz-enter space-y-4 rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
          <h3 className="text-lg font-semibold text-slate-900">
            Break before Module 2: Hören (Listening)
          </h3>
          <p className="text-sm text-slate-700">
            Lesen has been saved. Your reading score will be revealed at the end of
            the full mock exam.
          </p>
          <ul className="list-disc space-y-1 pl-5 text-xs text-slate-600">
            <li>30-minute countdown timer begins as soon as you start Hören.</li>
            <li>
              Strict Goethe play limits apply: Teil 1 &amp; Teil 4 play up to 2 times;
              Teil 2 &amp; Teil 3 play once.
            </li>
            <li>Check your volume or headphones before beginning.</li>
          </ul>
          <div className="flex flex-wrap items-center gap-3 pt-2">
            <button
              type="button"
              disabled={advancing}
              onClick={() => void handleAdvanceNext()}
              className="min-h-[44px] rounded-lg bg-slate-900 px-5 py-2.5 text-sm font-semibold text-white hover:bg-slate-800 disabled:opacity-50"
            >
              {advancing ? "Starting Hören..." : "Begin Hören Module"}
            </button>
            <button
              type="button"
              onClick={onExitLobby}
              className="min-h-[44px] rounded-lg border border-slate-300 bg-white px-4 py-2 text-sm font-medium text-slate-800 hover:bg-slate-100"
            >
              Pause &amp; return to lobby
            </button>
          </div>
        </div>
      )}

      {mockState.stage === "hoeren" && mockState.active_attempt && (
        <HoerenPlayer
          key={mockState.active_attempt.attempt_id}
          initialAttempt={mockState.active_attempt}
          ttsVoiceLang={ttsVoiceLang}
          onExitLobby={onExitLobby}
          onMockSubmitted={() => void refreshMock()}
        />
      )}

      {mockState.stage === "break_schreiben" && (
        <div className="rz-enter space-y-4 rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
          <h3 className="text-lg font-semibold text-slate-900">
            Break before Module 3: Schreiben (Writing)
          </h3>
          <p className="text-sm text-slate-700">
            Hören has been saved. Take a breath before starting the writing tasks.
          </p>
          <ul className="list-disc space-y-1 pl-5 text-xs text-slate-600">
            <li>30-minute countdown timer begins as soon as you start Schreiben.</li>
            <li>
              Teil 1: short informal SMS (20–30 words). Teil 2: semi-formal email (30–40 words).
            </li>
            <li>Cover all 3 required content points in each task.</li>
          </ul>
          <div className="flex flex-wrap items-center gap-3 pt-2">
            <button
              type="button"
              disabled={advancing}
              onClick={() => void handleAdvanceNext()}
              className="min-h-[44px] rounded-lg bg-slate-900 px-5 py-2.5 text-sm font-semibold text-white hover:bg-slate-800 disabled:opacity-50"
            >
              {advancing ? "Starting Schreiben..." : "Begin Schreiben Module"}
            </button>
            <button
              type="button"
              onClick={onExitLobby}
              className="min-h-[44px] rounded-lg border border-slate-300 bg-white px-4 py-2 text-sm font-medium text-slate-800 hover:bg-slate-100"
            >
              Pause &amp; return to lobby
            </button>
          </div>
        </div>
      )}

      {mockState.stage === "schreiben" && mockState.active_attempt && (
        <SchreibenPlayer
          key={mockState.active_attempt.attempt_id}
          initialAttempt={mockState.active_attempt}
          onExitLobby={onExitLobby}
          onMockSubmitted={() => void refreshMock()}
        />
      )}

      {mockState.stage === "break_sprechen" && !sprechenStarted && (
        <div className="rz-enter space-y-4 rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
          <h3 className="text-lg font-semibold text-slate-900">
            Break before Final Module 4: Sprechen (Speaking)
          </h3>
          <p className="text-sm text-slate-700">
            All three written modules (Lesen, Hören, Schreiben) are submitted. Your
            full 100-point practice report unlocks right after Sprechen finishes.
          </p>
          <ul className="list-disc space-y-1 pl-5 text-xs text-slate-600">
            <li>Intro, Teil 1 (Ask &amp; Answer), Teil 2 (Topic), Teil 3 (Plan Together).</li>
            <li>Speak clearly into your microphone, or use the text input fallback if needed.</li>
          </ul>
          <div className="flex flex-wrap items-center gap-3 pt-2">
            <button
              type="button"
              onClick={() => setSprechenStarted(true)}
              className="min-h-[44px] rounded-lg bg-slate-900 px-5 py-2.5 text-sm font-semibold text-white hover:bg-slate-800"
            >
              {statuses.sprechen === "in_progress"
                ? "Resume Sprechen Exam"
                : "Begin Sprechen Exam"}
            </button>
            <button
              type="button"
              onClick={onExitLobby}
              className="min-h-[44px] rounded-lg border border-slate-300 bg-white px-4 py-2 text-sm font-medium text-slate-800 hover:bg-slate-100"
            >
              Pause &amp; return to lobby
            </button>
          </div>
        </div>
      )}

      {(mockState.stage === "sprechen" ||
        (mockState.stage === "break_sprechen" && sprechenStarted)) && (
        <ExamRoom
          mockId={mockState.mock_id}
          profileId={profileId}
          speechRecognitionLang={speechRecognitionLang}
          ttsVoiceLang={ttsVoiceLang}
          onExitLobby={onExitLobby}
          onReportReady={() => void refreshMock()}
          onMockComplete={() => void refreshMock()}
        />
      )}

      {mockState.stage === "completed" && mockState.result && (
        <div className="rz-enter space-y-5">
          <div
            className={`rounded-xl border p-5 shadow-sm ${
              mockState.result.passed
                ? "border-emerald-300 bg-emerald-50"
                : "border-amber-300 bg-amber-50"
            }`}
          >
            <div className="flex flex-wrap items-start justify-between gap-4">
              <div>
                <p className="text-xs font-semibold uppercase tracking-wide text-slate-600">
                  Full Mock Practice Estimate
                </p>
                <h3 className="mt-1 text-2xl font-bold text-slate-900">
                  <AnimatedCounter
                    value={mockState.result.total_score}
                    decimals={mockState.result.total_score % 1 === 0 ? 0 : 1}
                    suffix={` / ${mockState.result.total_max} points`}
                  />
                </h3>
                <p className="mt-1 text-xs text-slate-700">
                  Pass criteria: ≥{mockState.result.pass_rules.pass_total} total, ≥
                  {mockState.result.pass_rules.pass_written_min}/75 written, ≥
                  {mockState.result.pass_rules.pass_oral_min}/25 oral.
                </p>
              </div>
              <span
                className={`rounded-full border px-3.5 py-1.5 text-sm font-semibold ${
                  mockState.result.passed
                    ? "border-emerald-400 bg-emerald-100 text-emerald-900"
                    : "border-amber-400 bg-amber-100 text-amber-900"
                }`}
              >
                {mockState.result.passed
                  ? "Estimated Pass (Bestanden)"
                  : "Below Pass Estimate"}
              </span>
            </div>
            <p className="mt-3 rounded-lg border border-slate-200/80 bg-white/80 px-3 py-2 text-xs text-slate-700">
              {mockState.result.disclaimer}
            </p>
          </div>

          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
              <p className="text-xs font-semibold uppercase text-slate-500">
                Written Combined (Lesen + Hören + Schreiben)
              </p>
              <p className="mt-1 text-xl font-bold text-slate-900">
                {mockState.result.written_total} / {mockState.result.written_max}
              </p>
              <p className="mt-1 text-xs text-slate-600">
                Minimum required: {mockState.result.pass_rules.pass_written_min} / 75
              </p>
            </div>
            <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
              <p className="text-xs font-semibold uppercase text-slate-500">
                Oral Estimate (Sprechen)
              </p>
              <p className="mt-1 text-xl font-bold text-slate-900">
                {mockState.result.oral_total} / {mockState.result.oral_max}
              </p>
              <p className="mt-1 text-xs text-slate-600">
                {mockState.result.modules.sprechen.note}
              </p>
            </div>
          </div>

          <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
            {(["lesen", "hoeren", "schreiben"] as const).map((modKey) => {
              const mod = mockState.result!.modules[modKey];
              return (
                <div
                  key={modKey}
                  className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm"
                >
                  <div className="flex items-center justify-between gap-2">
                    <h4 className="text-sm font-semibold capitalize text-slate-900">
                      {modKey} ({mod.set_id})
                    </h4>
                    <span className="rounded-full bg-slate-100 px-2.5 py-0.5 text-xs font-semibold text-slate-800">
                      {mod.scaled_score} / {mod.max_scaled} pts
                    </span>
                  </div>
                  <p className="mt-1 text-xs text-slate-600">
                    Raw score: {mod.raw_score} / {mod.max_raw} (×1.25 scale)
                  </p>
                </div>
              );
            })}

            <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
              <div className="flex items-center justify-between gap-2">
                <h4 className="text-sm font-semibold text-slate-900">
                  Sprechen (Rough Estimate)
                </h4>
                <span className="rounded-full bg-slate-100 px-2.5 py-0.5 text-xs font-semibold text-slate-800">
                  {mockState.result.modules.sprechen.scaled_score} /{" "}
                  {mockState.result.modules.sprechen.max_scaled} pts
                </span>
              </div>
              <p className="mt-1 text-xs text-slate-600">
                Task fulfilment: {mockState.result.modules.sprechen.task_fulfilment_score}/5 ·
                Language: {mockState.result.modules.sprechen.language_score}/5 ·
                Pronunciation: Not assessed
              </p>
              {mockState.result.modules.sprechen.report && (
                <button
                  type="button"
                  onClick={() => setShowSprechenDetails((v) => !v)}
                  className="mt-2 text-xs font-semibold text-sky-800 underline hover:text-sky-900"
                >
                  {showSprechenDetails
                    ? "Hide Sprechen rubric feedback"
                    : "View Sprechen rubric feedback"}
                </button>
              )}
            </div>
          </div>

          {showSprechenDetails && mockState.result.modules.sprechen.report && (
            <div className="space-y-3 rounded-xl border border-slate-200 bg-slate-50 p-4 text-xs text-slate-700">
              <p>
                <strong>Task fulfilment:</strong>{" "}
                {mockState.result.modules.sprechen.report.task_fulfilment.reason}
              </p>
              <p>
                <strong>Language:</strong>{" "}
                {mockState.result.modules.sprechen.report.language.reason}
              </p>
              {mockState.result.modules.sprechen.report.mistakes.length > 0 && (
                <div>
                  <strong>Top mistakes:</strong>
                  <ul className="mt-1 list-disc space-y-1 pl-5">
                    {mockState.result.modules.sprechen.report.mistakes.map(
                      (m, idx) => (
                        <li key={idx}>
                          <span className="line-through text-rose-700">{m.mistake}</span>{" "}
                          → <strong className="text-emerald-800">{m.correction}</strong>{" "}
                          ({m.note})
                        </li>
                      ),
                    )}
                  </ul>
                </div>
              )}
            </div>
          )}

          <div className="flex flex-wrap items-center justify-end gap-3 pt-2">
            <button
              type="button"
              onClick={onOpenDashboard}
              className="min-h-[44px] rounded-lg border border-slate-300 bg-white px-4 py-2 text-sm font-semibold text-slate-800 hover:bg-slate-100"
            >
              Open Progress Dashboard
            </button>
            <button
              type="button"
              onClick={onExitLobby}
              className="min-h-[44px] rounded-lg bg-slate-900 px-5 py-2 text-sm font-semibold text-white hover:bg-slate-800"
            >
              Back to Lobby
            </button>
          </div>
        </div>
      )}
    </section>
  );
}
