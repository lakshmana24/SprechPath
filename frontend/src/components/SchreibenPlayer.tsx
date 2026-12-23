import { useCallback, useEffect, useRef, useState } from "react";
import type {
  AttemptStateResponse,
  AttemptSubmitResult,
  SchreibenPublicPayload,
  SchreibenTaskEvaluation,
} from "../lib/ws";
import { AnimatedCounter, ProgressBar } from "./ui/MotionPrimitives";

interface SchreibenPlayerProps {
  initialAttempt: AttemptStateResponse;
  onExitLobby: () => void;
  onMockSubmitted?: () => void;
}

const CRITERION_LABELS: Record<
  keyof SchreibenTaskEvaluation["criteria"],
  string
> = {
  task_fulfilment: "Aufgabenerfüllung (Task fulfilment)",
  coherence: "Kohärenz (Coherence)",
  vocabulary: "Wortschatz (Vocabulary)",
  structures: "Strukturen (Structures)",
};

function countWords(text: string): number {
  const trimmed = text.trim();
  if (!trimmed) {
    return 0;
  }
  return trimmed.split(/\s+/).filter(Boolean).length;
}

function formatClock(totalSeconds: number): string {
  const safe = Math.max(0, totalSeconds);
  const mins = Math.floor(safe / 60);
  const secs = safe % 60;
  return `${String(mins).padStart(2, "0")}:${String(secs).padStart(2, "0")}`;
}

export function SchreibenPlayer({
  initialAttempt,
  onExitLobby,
  onMockSubmitted,
}: SchreibenPlayerProps) {
  const payload = initialAttempt.payload as SchreibenPublicPayload;
  const tasks = payload.tasks;

  const [activeIndex, setActiveIndex] = useState(0);
  const [answers, setAnswers] = useState<Record<string, string>>(
    initialAttempt.answers ?? {},
  );
  const [checkedPoints, setCheckedPoints] = useState<Record<string, boolean>>(
    {},
  );
  const [evaluations, setEvaluations] = useState<
    Record<string, SchreibenTaskEvaluation>
  >(initialAttempt.evaluations ?? {});
  const [evaluatingTaskId, setEvaluatingTaskId] = useState<string | null>(null);
  const [evalError, setEvalError] = useState<string | null>(null);

  const [saveStatus, setSaveStatus] = useState<
    "idle" | "saving" | "saved" | "error"
  >("idle");
  const [submitting, setSubmitting] = useState(false);
  const [submitError, setSubmitError] = useState<string | null>(null);
  const [result, setResult] = useState<AttemptSubmitResult | null>(
    initialAttempt.result ?? null,
  );
  const [secondsClock, setSecondsClock] = useState<number>(() => {
    if (initialAttempt.mode !== "practice") {
      if (typeof initialAttempt.remaining_seconds === "number") {
        return initialAttempt.remaining_seconds;
      }
      return (initialAttempt.timer_minutes ?? 30) * 60;
    }
    return 0;
  });

  const saveTimerRef = useRef<number | null>(null);
  const answersRef = useRef(answers);
  const autoSubmittedRef = useRef(false);
  const onMockSubmittedRef = useRef(onMockSubmitted);

  useEffect(() => {
    onMockSubmittedRef.current = onMockSubmitted;
  }, [onMockSubmitted]);

  useEffect(() => {
    answersRef.current = answers;
  }, [answers]);

  useEffect(() => {
    return () => {
      if (saveTimerRef.current !== null) {
        window.clearTimeout(saveTimerRef.current);
      }
    };
  }, []);

  const persistAnswers = useCallback(
    async (nextAnswers: Record<string, string>) => {
      if (result) {
        return;
      }
      setSaveStatus("saving");
      try {
        const res = await fetch(
          `/api/attempts/${initialAttempt.attempt_id}/answers`,
          {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            credentials: "include",
            body: JSON.stringify({ answers: nextAnswers }),
          },
        );
        setSaveStatus(res.ok ? "saved" : "error");
      } catch {
        setSaveStatus("error");
      }
    },
    [initialAttempt.attempt_id, result],
  );

  const handleSubmit = useCallback(
    async (latestAnswers?: Record<string, string>) => {
      if (saveTimerRef.current !== null) {
        window.clearTimeout(saveTimerRef.current);
        saveTimerRef.current = null;
      }
      setSubmitting(true);
      setSubmitError(null);
      try {
        const res = await fetch(
          `/api/attempts/${initialAttempt.attempt_id}/submit`,
          {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            credentials: "include",
            body: JSON.stringify({
              answers: latestAnswers ?? answersRef.current,
            }),
          },
        );
        if (!res.ok) {
          const detail = (await res.json().catch(() => ({}))) as {
            detail?: string;
          };
          throw new Error(detail.detail ?? "Submission failed.");
        }
        const submitted = (await res.json()) as AttemptSubmitResult;
        if (onMockSubmittedRef.current) {
          onMockSubmittedRef.current();
          return;
        }
        setResult(submitted);
      } catch (err) {
        setSubmitError(
          err instanceof Error ? err.message : "Could not submit Schreiben.",
        );
      } finally {
        setSubmitting(false);
      }
    },
    [initialAttempt.attempt_id],
  );

  useEffect(() => {
    if (result) {
      return;
    }
    const id = window.setInterval(() => {
      setSecondsClock((prev) => {
        if (initialAttempt.mode === "practice") {
          return prev + 1;
        }
        const next = Math.max(0, prev - 1);
        if (next === 0 && !autoSubmittedRef.current) {
          autoSubmittedRef.current = true;
          void handleSubmit();
        }
        return next;
      });
    }, 1000);
    return () => window.clearInterval(id);
  }, [initialAttempt.mode, result, handleSubmit]);

  function scheduleAutosave(nextAnswers: Record<string, string>) {
    if (result) {
      return;
    }
    if (saveTimerRef.current !== null) {
      window.clearTimeout(saveTimerRef.current);
    }
    saveTimerRef.current = window.setTimeout(() => {
      void persistAnswers(nextAnswers);
    }, 600);
  }

  function updateTaskText(taskId: string, text: string) {
    if (result) {
      return;
    }
    const next = { ...answers, [taskId]: text };
    setAnswers(next);
    scheduleAutosave(next);
  }

  async function handleEvaluateSingle(taskId: string) {
    if (result || evaluatingTaskId) {
      return;
    }
    setEvaluatingTaskId(taskId);
    setEvalError(null);
    try {
      const res = await fetch(
        `/api/schreiben/${initialAttempt.attempt_id}/evaluate`,
        {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          credentials: "include",
          body: JSON.stringify({
            task_id: taskId,
            text: answers[taskId] ?? "",
          }),
        },
      );
      if (!res.ok) {
        const body = (await res.json().catch(() => ({}))) as {
          detail?: string;
        };
        throw new Error(body.detail ?? "Evaluation failed.");
      }
      const data = (await res.json()) as {
        evaluation?: SchreibenTaskEvaluation;
      };
      if (data.evaluation) {
        setEvaluations((prev) => ({
          ...prev,
          [taskId]: data.evaluation as SchreibenTaskEvaluation,
        }));
      }
    } catch (err) {
      setEvalError(
        err instanceof Error ? err.message : "Could not evaluate draft.",
      );
    } finally {
      setEvaluatingTaskId(null);
    }
  }

  function renderTaskFeedback(ev: SchreibenTaskEvaluation) {
    return (
      <div className="space-y-3 rounded-xl border border-slate-200 bg-slate-50 p-4 text-xs">
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-200 pb-2">
          <span className="font-semibold text-slate-900">
            Teil {ev.teil} Feedback (Practice Estimate)
          </span>
          <span className="rounded-full bg-slate-900 px-2.5 py-0.5 font-bold text-white">
            {ev.raw_score} / {ev.max_raw} pts
          </span>
        </div>

        {ev.grade_e_zeroed && (
          <p className="rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-rose-900">
            Grade E rule triggered (under 50% of required words or no content
            points addressed): total task score is 0.
          </p>
        )}

        <div className="flex flex-wrap gap-2">
          <span
            className={`rounded-full border px-2.5 py-0.5 ${
              ev.deterministic.word_status === "within_range"
                ? "border-emerald-200 bg-emerald-50 text-emerald-900"
                : "border-amber-200 bg-amber-50 text-amber-900"
            }`}
          >
            Words: {ev.deterministic.word_count} ({ev.deterministic.word_min}–
            {ev.deterministic.word_max})
          </span>
          <span
            className={`rounded-full border px-2.5 py-0.5 ${
              ev.deterministic.register_ok
                ? "border-emerald-200 bg-emerald-50 text-emerald-900"
                : "border-rose-200 bg-rose-50 text-rose-900"
            }`}
          >
            Register: {ev.deterministic.register_note}
          </span>
          <span
            className={`rounded-full border px-2.5 py-0.5 ${
              ev.deterministic.has_greeting && ev.deterministic.has_closing
                ? "border-emerald-200 bg-emerald-50 text-emerald-900"
                : "border-amber-200 bg-amber-50 text-amber-900"
            }`}
          >
            Greeting: {ev.deterministic.has_greeting ? "Yes" : "Missing"} ·
            Closing: {ev.deterministic.has_closing ? "Yes" : "Missing"}
          </span>
        </div>

        <div className="space-y-1.5">
          <p className="font-semibold text-slate-800">Content Points:</p>
          {ev.content_points.map((cp, i) => (
            <div
              key={i}
              className={`rounded border px-3 py-1.5 ${
                cp.covered
                  ? "border-emerald-200 bg-emerald-50/70 text-emerald-950"
                  : "border-rose-200 bg-rose-50/70 text-rose-950"
              }`}
            >
              <span className="font-semibold">
                {cp.covered ? "✓ Covered" : "✗ Missing"}:
              </span>{" "}
              {cp.point}
              {cp.quote && (
                <span className="ml-1 italic text-slate-600">
                  (“{cp.quote}”)
                </span>
              )}
            </div>
          ))}
        </div>

        <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
          {(
            Object.entries(ev.criteria) as [
              keyof SchreibenTaskEvaluation["criteria"],
              SchreibenTaskEvaluation["criteria"]["coherence"],
            ][]
          ).map(([key, c]) => (
            <div
              key={key}
              className="rounded-lg border border-slate-200 bg-white p-2.5"
            >
              <div className="flex items-center justify-between font-semibold text-slate-900">
                <span>{CRITERION_LABELS[key]}</span>
                <span>
                  {c.grade} ({c.score}/2.5)
                </span>
              </div>
              <p className="mt-1 text-slate-600">{c.reason}</p>
            </div>
          ))}
        </div>

        {ev.corrections.length > 0 && (
          <div className="space-y-1.5">
            <p className="font-semibold text-slate-800">
              Top Corrections (up to 3):
            </p>
            {ev.corrections.map((corr, idx) => (
              <div
                key={idx}
                className="rounded-lg border border-slate-200 bg-white p-2.5"
              >
                <p>
                  <span className="text-rose-700 line-through">
                    {corr.original}
                  </span>{" "}
                  →{" "}
                  <span className="font-semibold text-emerald-800">
                    {corr.correction}
                  </span>
                </p>
                <p className="mt-0.5 text-slate-700">{corr.explanation_de}</p>
                <p className="text-slate-500">{corr.explanation_en}</p>
              </div>
            ))}
          </div>
        )}
      </div>
    );
  }

  const activeTask = tasks[activeIndex] ?? tasks[0];
  const activeText = activeTask ? (answers[activeTask.id] ?? "") : "";
  const activeWords = countWords(activeText);
  const activeUnderHalf = activeTask
    ? activeWords > 0 && activeWords < Math.floor(activeTask.word_min / 2)
    : false;
  const activeInRange = activeTask
    ? activeWords >= activeTask.word_min && activeWords <= activeTask.word_max
    : false;

  const completedTasks = tasks.filter(
    (t) => countWords(answers[t.id] ?? "") > 0,
  ).length;

  return (
    <section className="sp-enter mt-6 space-y-5" aria-label="Schreiben writing player">
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-200 bg-slate-900 px-5 py-4 text-white">
        <div>
          <p className="text-xs font-medium uppercase tracking-wider text-slate-300">
            Schreiben · {initialAttempt.set_id} ·{" "}
            {initialAttempt.mode === "practice" ? "Practice Mode" : "Exam Mode"}
          </p>
          <h2 className="text-lg font-semibold">
            {activeTask
              ? `Teil ${activeTask.teil} — ${activeTask.task_type.toUpperCase()} (${activeTask.register})`
              : "Schreiben"}
          </h2>
        </div>

        <div className="flex flex-wrap items-center gap-3 text-xs">
          <span
            className={`rounded-full px-3 py-1 font-mono ${
              initialAttempt.mode !== "practice" && secondsClock <= 300
                ? "sp-timer-urgent bg-amber-600 text-white"
                : "bg-slate-800 text-slate-100"
            }`}
          >
            {initialAttempt.mode === "practice"
              ? `Elapsed ${formatClock(secondsClock)}`
              : `Left ${formatClock(secondsClock)}`}
          </span>
          {!result && (
            <span
              className={`rounded-full px-3 py-1 transition-colors ${
                saveStatus === "saved"
                  ? "bg-emerald-800 text-emerald-100"
                  : "bg-slate-800 text-slate-200"
              }`}
            >
              {saveStatus === "saving"
                ? "Saving..."
                : saveStatus === "saved"
                  ? "✓ Saved"
                  : saveStatus === "error"
                    ? "Save warning"
                    : "Ready"}
            </span>
          )}
        </div>
      </div>

      {!result && (
        <ProgressBar
          value={completedTasks}
          max={tasks.length}
          label="Schreiben Tasks Drafted"
        />
      )}

      {result && (
        <div className="space-y-4 rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
          <div className="flex flex-wrap items-center justify-between gap-4 border-b border-slate-200 pb-4">
            <div>
              <h3 className="text-lg font-semibold text-slate-900">
                Schreiben Result ({result.mode === "practice" ? "Practice" : "Exam"})
              </h3>
              <p className="mt-1 text-xs text-slate-600">{result.disclaimer}</p>
            </div>
            <div className="text-right">
              <p className="text-2xl font-bold text-slate-900">
                <AnimatedCounter
                  value={result.scaled_score}
                  decimals={result.scaled_score % 1 === 0 ? 0 : 2}
                  suffix={` / ${result.max_scaled}`}
                />
              </p>
              <p className="text-xs text-slate-600">
                Raw:{" "}
                <AnimatedCounter
                  value={result.raw_score}
                  decimals={result.raw_score % 1 === 0 ? 0 : 2}
                  suffix={` / ${result.max_raw} (×1.25 scale)`}
                />
              </p>
            </div>
          </div>

          {result.feedback_hidden ? (
            <p className="rounded-lg border border-slate-200 bg-slate-50 px-4 py-3 text-sm text-slate-700">
              Exam mode hides detailed task corrections during/immediately after
              practice exams. Your score has been saved.
            </p>
          ) : (
            <div className="space-y-4">
              {(result.tasks ?? []).map((taskEval) => (
                <div key={taskEval.task_id}>{renderTaskFeedback(taskEval)}</div>
              ))}
            </div>
          )}

          <button
            type="button"
            onClick={onExitLobby}
            className="rounded-lg bg-slate-900 px-4 py-2 text-sm font-semibold text-white hover:bg-slate-800"
          >
            Back to lobby
          </button>
        </div>
      )}

      {!result && activeTask && (
        <>
          <div
            className="flex flex-wrap gap-2"
            role="tablist"
            aria-label="Schreiben tasks"
          >
            {tasks.map((t, idx) => {
              const wc = countWords(answers[t.id] ?? "");
              const active = idx === activeIndex;
              return (
                <button
                  key={t.id}
                  type="button"
                  role="tab"
                  aria-selected={active}
                  onClick={() => setActiveIndex(idx)}
                  className={`rounded-lg border px-3.5 py-2 text-xs font-semibold transition focus:outline-none focus:ring-2 focus:ring-slate-500 ${
                    active
                      ? "border-slate-900 bg-slate-900 text-white"
                      : "border-slate-300 bg-white text-slate-700 hover:bg-slate-100"
                  }`}
                >
                  Teil {t.teil}: {t.task_type.toUpperCase()} ({wc}w)
                </button>
              );
            })}
          </div>

          <div
            key={activeTask.id}
            className="sp-enter grid grid-cols-1 gap-5 lg:grid-cols-12"
          >
            <div className="space-y-4 rounded-xl border border-slate-200 bg-white p-5 shadow-sm lg:col-span-5">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="rounded bg-slate-100 px-2 py-0.5 text-xs font-semibold text-slate-800">
                  Register: {activeTask.register}
                </span>
                <span className="text-xs font-medium text-slate-600">
                  Target: {activeTask.word_min}–{activeTask.word_max} words
                </span>
              </div>

              <p className="text-sm leading-relaxed text-slate-800">
                {activeTask.situation}
              </p>

              <div className="space-y-2">
                <p className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                  3 Required Content Points (Checklist)
                </p>
                {activeTask.content_points.map((pt, idx) => {
                  const key = `${activeTask.id}:${idx}`;
                  const checked = Boolean(checkedPoints[key]);
                  const aiCovered =
                    evaluations[activeTask.id]?.content_points[idx]?.covered;
                  return (
                    <label
                      key={key}
                      className="flex cursor-pointer items-start gap-2.5 rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 text-xs text-slate-800"
                    >
                      <input
                        type="checkbox"
                        checked={checked}
                        onChange={(e) =>
                          setCheckedPoints((prev) => ({
                            ...prev,
                            [key]: e.target.checked,
                          }))
                        }
                        className="mt-0.5 h-4 w-4 rounded border-slate-300"
                      />
                      <span className="flex-1">{pt}</span>
                      {aiCovered !== undefined && (
                        <span
                          className={`rounded px-1.5 py-0.5 text-[10px] font-semibold ${
                            aiCovered
                              ? "bg-emerald-100 text-emerald-900"
                              : "bg-rose-100 text-rose-900"
                          }`}
                        >
                          {aiCovered ? "AI ✓" : "AI ✗"}
                        </span>
                      )}
                    </label>
                  );
                })}
              </div>
            </div>

            <div className="space-y-3 rounded-xl border border-slate-200 bg-white p-5 shadow-sm lg:col-span-7">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <label
                  htmlFor={`schreiben-input-${activeTask.id}`}
                  className="text-sm font-semibold text-slate-900"
                >
                  Your {activeTask.task_type === "sms" ? "SMS" : "Email"}
                </label>
                <span
                  aria-live="polite"
                  className={`rounded-full border px-3 py-0.5 text-xs font-semibold ${
                    activeUnderHalf
                      ? "border-rose-300 bg-rose-50 text-rose-900"
                      : activeInRange
                        ? "border-emerald-300 bg-emerald-50 text-emerald-900"
                        : "border-amber-300 bg-amber-50 text-amber-900"
                  }`}
                >
                  {activeWords} / {activeTask.word_min}–{activeTask.word_max}{" "}
                  words
                  {activeUnderHalf ? " (<50% minimum)" : ""}
                </span>
              </div>

              {initialAttempt.mode !== "practice" && (
                <p className="text-xs text-slate-500">
                  Exam mode: browser spellcheck and autocorrect are disabled.
                </p>
              )}

              <textarea
                id={`schreiben-input-${activeTask.id}`}
                rows={8}
                value={activeText}
                onChange={(e) => updateTaskText(activeTask.id, e.target.value)}
                spellCheck={initialAttempt.mode === "practice"}
                autoCorrect={
                  initialAttempt.mode === "practice" ? "on" : "off"
                }
                autoCapitalize={
                  initialAttempt.mode === "practice" ? "sentences" : "off"
                }
                placeholder={`Write your ${activeTask.task_type} in German (${activeTask.register})...`}
                className="w-full rounded-lg border border-slate-300 p-3 text-sm leading-relaxed text-slate-900 focus:border-slate-500 focus:outline-none focus:ring-2 focus:ring-slate-400"
              />

              {initialAttempt.mode === "practice" && (
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <button
                    type="button"
                    disabled={
                      evaluatingTaskId !== null || activeText.trim().length === 0
                    }
                    onClick={() => void handleEvaluateSingle(activeTask.id)}
                    className="rounded-lg border border-slate-900 bg-white px-3.5 py-2 text-xs font-semibold text-slate-900 hover:bg-slate-100 disabled:cursor-not-allowed disabled:opacity-50"
                  >
                    {evaluatingTaskId === activeTask.id
                      ? "Evaluating..."
                      : "Check draft (Practice AI feedback)"}
                  </button>
                </div>
              )}

              {evalError && (
                <p
                  role="alert"
                  className="rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-800"
                >
                  {evalError}
                </p>
              )}

              {initialAttempt.mode === "practice" &&
                evaluations[activeTask.id] &&
                renderTaskFeedback(evaluations[activeTask.id])}
            </div>
          </div>

          {submitError && (
            <p
              role="alert"
              className="rounded-lg border border-rose-200 bg-rose-50 px-4 py-2 text-xs text-rose-800"
            >
              {submitError}
            </p>
          )}

          <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-200 bg-white px-5 py-4 shadow-sm">
            <div className="flex gap-2">
              <button
                type="button"
                disabled={activeIndex === 0}
                onClick={() => setActiveIndex((i) => Math.max(0, i - 1))}
                className="rounded-lg border border-slate-300 bg-white px-3.5 py-2 text-xs font-medium text-slate-800 hover:bg-slate-100 disabled:opacity-40"
              >
                Previous Task
              </button>
              <button
                type="button"
                disabled={activeIndex >= tasks.length - 1}
                onClick={() =>
                  setActiveIndex((i) => Math.min(tasks.length - 1, i + 1))
                }
                className="rounded-lg border border-slate-300 bg-white px-3.5 py-2 text-xs font-medium text-slate-800 hover:bg-slate-100 disabled:opacity-40"
              >
                Next Task
              </button>
            </div>

            <div className="flex gap-3">
              <button
                type="button"
                onClick={onExitLobby}
                className="rounded-lg border border-slate-300 bg-white px-4 py-2 text-xs font-medium text-slate-700 hover:bg-slate-100"
              >
                Save &amp; exit
              </button>
              <button
                type="button"
                disabled={submitting}
                onClick={() => void handleSubmit()}
                className="rounded-lg bg-slate-900 px-5 py-2 text-xs font-semibold text-white hover:bg-slate-800 disabled:opacity-50"
              >
                {submitting ? "Evaluating & submitting..." : "Submit Schreiben"}
              </button>
            </div>
          </div>
        </>
      )}
    </section>
  );
}
