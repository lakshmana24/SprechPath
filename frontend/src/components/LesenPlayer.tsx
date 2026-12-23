import { KeyboardEvent, useEffect, useRef, useState } from "react";
import type {
  AttemptStateResponse,
  AttemptSubmitResult,
  LesenPublicPayload,
  LesenPublicTeil,
} from "../lib/ws";
import { AnimatedCounter, ProgressBar } from "./ui/MotionPrimitives";

interface LesenPlayerProps {
  initialAttempt: AttemptStateResponse;
  onExitLobby: () => void;
  onMockSubmitted?: () => void;
}

function formatClock(totalSeconds: number): string {
  const safe = Math.max(0, totalSeconds);
  const mins = Math.floor(safe / 60);
  const secs = safe % 60;
  return `${String(mins).padStart(2, "0")}:${String(secs).padStart(2, "0")}`;
}

export function LesenPlayer({
  initialAttempt,
  onExitLobby,
  onMockSubmitted,
}: LesenPlayerProps) {
  const teile = (initialAttempt.payload as LesenPublicPayload).teile;
  const [activeTeilIndex, setActiveTeilIndex] = useState(0);
  const [answers, setAnswers] = useState<Record<string, string>>(
    initialAttempt.answers ?? {},
  );
  const [selectedAd, setSelectedAd] = useState<string | null>(null);
  const [saveStatus, setSaveStatus] = useState<"idle" | "saving" | "saved" | "error">("idle");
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

  // Countdown in exam mode, elapsed count-up in practice mode.
  useEffect(() => {
    if (result) {
      return;
    }
    const timer = window.setInterval(() => {
      setSecondsClock((prev) => {
        if (initialAttempt.mode !== "practice") {
          return Math.max(0, prev - 1);
        }
        return prev + 1;
      });
    }, 1000);
    return () => window.clearInterval(timer);
  }, [initialAttempt.mode, result]);

  useEffect(() => {
    if (
      !result &&
      initialAttempt.mode !== "practice" &&
      secondsClock === 0 &&
      !autoSubmittedRef.current
    ) {
      autoSubmittedRef.current = true;
      void handleSubmit();
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [secondsClock, result, initialAttempt.mode]);

  useEffect(() => {
    return () => {
      if (saveTimerRef.current !== null) {
        window.clearTimeout(saveTimerRef.current);
      }
    };
  }, []);

  function scheduleAutosave(nextAnswers: Record<string, string>) {
    if (saveTimerRef.current !== null) {
      window.clearTimeout(saveTimerRef.current);
    }
    setSaveStatus("saving");
    saveTimerRef.current = window.setTimeout(() => {
      void persistAnswers(nextAnswers);
    }, 350);
  }

  async function persistAnswers(payload: Record<string, string>) {
    try {
      const res = await fetch(
        `/api/attempts/${initialAttempt.attempt_id}/answers`,
        {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          credentials: "include",
          body: JSON.stringify({ answers: payload }),
        },
      );
      if (!res.ok) {
        throw new Error(`HTTP ${res.status}`);
      }
      setSaveStatus("saved");
    } catch {
      setSaveStatus("error");
    }
  }

  function updateChoice(itemId: string, value: string) {
    if (result) {
      return;
    }
    setAnswers((prev) => {
      const next = { ...prev, [itemId]: value };
      scheduleAutosave(next);
      return next;
    });
  }

  function assignTeil4Match(itemId: string, label: string) {
    if (result) {
      return;
    }
    const normalized = label.toLowerCase() === "x" ? "X" : label.toLowerCase();
    const currentTeil = teile[activeTeilIndex];
    const teil4ItemIds =
      currentTeil && currentTeil.teil === 4
        ? currentTeil.items.map((it) => it.id)
        : [];

    setAnswers((prev) => {
      const next = { ...prev };
      if (!normalized) {
        delete next[itemId];
      } else {
        // Ads a..f can be used at most once; move from previous person if needed.
        if (normalized !== "X") {
          for (const otherId of teil4ItemIds) {
            if (otherId !== itemId && next[otherId] === normalized) {
              delete next[otherId];
            }
          }
        }
        next[itemId] = normalized;
      }
      scheduleAutosave(next);
      return next;
    });
    setSelectedAd(null);
  }

  function handlePersonKeyDown(
    event: KeyboardEvent<HTMLDivElement>,
    itemId: string,
  ) {
    const key = event.key.toLowerCase();
    if (["a", "b", "c", "d", "e", "f", "x"].includes(key)) {
      event.preventDefault();
      assignTeil4Match(itemId, key === "x" ? "X" : key);
    } else if (event.key === "Backspace" || event.key === "Delete") {
      event.preventDefault();
      assignTeil4Match(itemId, "");
    } else if ((event.key === "Enter" || event.key === " ") && selectedAd) {
      event.preventDefault();
      assignTeil4Match(itemId, selectedAd);
    }
  }

  async function handleSubmit() {
    if (submitting || result) {
      return;
    }
    if (saveTimerRef.current !== null) {
      window.clearTimeout(saveTimerRef.current);
      saveTimerRef.current = null;
    }
    setSubmitError(null);
    setSubmitting(true);
    try {
      const res = await fetch(
        `/api/attempts/${initialAttempt.attempt_id}/submit`,
        {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          credentials: "include",
          body: JSON.stringify({ answers: answersRef.current }),
        },
      );
      if (!res.ok) {
        const body = (await res.json().catch(() => ({}))) as { detail?: string };
        throw new Error(body.detail || `HTTP ${res.status}`);
      }
      const data = (await res.json()) as AttemptSubmitResult;
      if (onMockSubmittedRef.current) {
        onMockSubmittedRef.current();
        return;
      }
      setResult(data);
    } catch (err) {
      setSubmitError(
        err instanceof Error ? err.message : "Failed to submit Lesen answers.",
      );
    } finally {
      setSubmitting(false);
    }
  }

  if (result) {
    return (
      <section aria-labelledby="lesen-result-heading" className="mt-6 space-y-5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">
              Lesen — {result.set_id} ({result.mode})
            </p>
            <h2
              id="lesen-result-heading"
              className="text-xl font-semibold text-slate-900"
            >
              Lesen Result
            </h2>
          </div>
          <button
            type="button"
            onClick={onExitLobby}
            className="rounded-lg bg-slate-900 px-4 py-2 text-xs font-semibold text-white hover:bg-slate-800 focus:outline-none focus:ring-2 focus:ring-slate-500"
          >
            Back to lobby
          </button>
        </div>

        <div
          role="note"
          className="rounded-xl border border-amber-300 bg-amber-50 px-4 py-3 text-sm font-medium text-amber-950"
        >
          {result.disclaimer}
        </div>

        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
          <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
            <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">
              Raw Score
            </p>
            <p className="mt-1 text-2xl font-bold text-slate-900">
              <AnimatedCounter
                value={result.raw_score}
                decimals={0}
                suffix={` / ${result.max_raw}`}
              />
            </p>
          </div>
          <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
            <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">
              Scaled Module Score (×1.25)
            </p>
            <p className="mt-1 text-2xl font-bold text-slate-900">
              <AnimatedCounter
                value={result.scaled_score}
                decimals={result.scaled_score % 1 === 0 ? 0 : 2}
                suffix={` / ${result.max_scaled}`}
              />
            </p>
          </div>
        </div>

        {result.feedback_hidden ? (
          <div className="rounded-xl border border-slate-200 bg-slate-50 p-5 text-sm text-slate-700">
            Exam mode active: item-by-item keys and rationales are hidden after
            submission.
          </div>
        ) : (
          <div className="space-y-3">
            <h3 className="text-sm font-semibold uppercase tracking-wide text-slate-600">
              Per-Item Feedback
            </h3>
            {result.items.map((item) => (
              <div
                key={item.item_id}
                className={`rounded-xl border p-4 text-sm ${
                  item.correct
                    ? "border-emerald-300 bg-emerald-50/70"
                    : "border-rose-300 bg-rose-50/70"
                }`}
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="font-semibold text-slate-900">
                    Teil {item.teil} — {item.item_id}
                  </span>
                  <span
                    className={`rounded-full border px-2.5 py-0.5 text-xs font-semibold ${
                      item.correct
                        ? "border-emerald-400 bg-emerald-100 text-emerald-900"
                        : "border-rose-400 bg-rose-100 text-rose-900"
                    }`}
                  >
                    {item.correct ? "Correct (+1)" : `Incorrect (${item.flag ?? "wrong"})`}
                  </span>
                </div>
                <p className="mt-1.5 text-xs text-slate-700">
                  Your answer:{" "}
                  <strong>{item.user_answer || "(unanswered)"}</strong> |
                  Correct key: <strong>{item.correct_answer}</strong>
                </p>
                <p className="mt-1 text-xs text-slate-800">{item.rationale}</p>
              </div>
            ))}
          </div>
        )}
      </section>
    );
  }

  const activeTeil: LesenPublicTeil | undefined = teile[activeTeilIndex];
  const totalItems = teile.reduce((acc, t) => acc + t.items.length, 0);
  const answeredTotal = teile.reduce(
    (acc, t) => acc + t.items.filter((it) => Boolean(answers[it.id])).length,
    0,
  );
  const usedAdsInTeil4 = new Map<string, string>();
  if (activeTeil && activeTeil.teil === 4) {
    for (const item of activeTeil.items) {
      const val = answers[item.id];
      if (val && val !== "X") {
        usedAdsInTeil4.set(val, item.person_name);
      }
    }
  }

  return (
    <section aria-label="Lesen player" className="sp-enter mt-6 space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-200 bg-slate-900 px-5 py-4 text-white">
        <div>
          <p className="text-xs font-medium uppercase tracking-wider text-slate-300">
            Lesen — {initialAttempt.set_id} ({initialAttempt.mode} mode)
          </p>
          <h2 className="text-lg font-semibold">
            {activeTeil ? `Teil ${activeTeil.teil}: ${activeTeil.title}` : "Lesen"}
          </h2>
        </div>

        <div className="flex flex-wrap items-center gap-2.5 text-xs">
          <span className="rounded-full bg-slate-800 px-3 py-1 font-medium text-slate-100">
            Answered: {answeredTotal}/{totalItems}
          </span>
          <span
            className={`rounded-full px-3 py-1 font-mono ${
              initialAttempt.mode !== "practice" && secondsClock <= 300
                ? "sp-timer-urgent bg-amber-600 text-white"
                : "bg-slate-800 text-slate-100"
            }`}
          >
            {initialAttempt.mode === "practice"
              ? `Time: ${formatClock(secondsClock)}`
              : `Left: ${formatClock(secondsClock)}`}
          </span>
          <span
            className={`rounded-full px-3 py-1 transition-colors ${
              saveStatus === "saved"
                ? "bg-emerald-800 text-emerald-100"
                : "bg-slate-700 text-slate-200"
            }`}
          >
            {saveStatus === "saving"
              ? "Saving..."
              : saveStatus === "saved"
                ? "✓ Saved"
                : saveStatus === "error"
                  ? "Autosave retry on submit"
                  : "Ready"}
          </span>
        </div>
      </div>

      <ProgressBar
        value={answeredTotal}
        max={totalItems}
        label="Lesen Progress"
      />

      <div className="flex flex-wrap items-center justify-between gap-2">
        <div
          className="flex flex-wrap items-center gap-2"
          role="tablist"
          aria-label="Lesen parts"
        >
          {teile.map((t, index) => {
            const doneCount = t.items.filter((it) => Boolean(answers[it.id])).length;
            const isCurrent = index === activeTeilIndex;
            return (
              <button
                key={t.teil}
                type="button"
                role="tab"
                aria-selected={isCurrent}
                onClick={() => {
                  setSelectedAd(null);
                  setActiveTeilIndex(index);
                }}
                className={`rounded-lg border px-3.5 py-2 text-xs font-semibold transition focus:outline-none focus:ring-2 focus:ring-slate-500 ${
                  isCurrent
                    ? "border-slate-900 bg-slate-900 text-white"
                    : "border-slate-300 bg-white text-slate-800 hover:bg-slate-100"
                }`}
              >
                Teil {t.teil} ({doneCount}/{t.items.length})
              </button>
            );
          })}
        </div>

        <button
          type="button"
          onClick={onExitLobby}
          className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs font-medium text-slate-700 hover:bg-slate-100 focus:outline-none focus:ring-2 focus:ring-slate-400"
        >
          Save &amp; exit
        </button>
      </div>

      {submitError && (
        <div
          role="alert"
          className="rounded-xl border border-rose-300 bg-rose-50 px-4 py-3 text-sm text-rose-800"
        >
          {submitError}
        </div>
      )}

      {activeTeil && activeTeil.teil !== 4 && (
        <div
          key={activeTeil.teil}
          className="sp-enter grid grid-cols-1 gap-5 lg:grid-cols-12"
        >
          <article className="rounded-xl border border-slate-200 bg-slate-50 p-5 shadow-sm lg:col-span-6 lg:max-h-[34rem] lg:overflow-y-auto">
            <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">
              {activeTeil.text_type}
            </p>
            <h3 className="mt-1 text-base font-semibold text-slate-900">
              {activeTeil.title}
            </h3>
            <p className="mt-3 whitespace-pre-line text-sm leading-relaxed text-slate-800">
              {activeTeil.body}
            </p>
          </article>

          <div className="space-y-4 lg:col-span-6">
            {activeTeil.items.map((item, idx) => {
              const currentVal = answers[item.id] ?? "";
              return (
                <fieldset
                  key={item.id}
                  className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm"
                >
                  <legend className="px-1 text-sm font-semibold text-slate-900">
                    {idx + 1}. {item.prompt}
                  </legend>
                  <div className="mt-2.5 space-y-2" role="radiogroup">
                    {(["a", "b", "c"] as const).map((optKey) => {
                      const selected = currentVal === optKey;
                      return (
                        <button
                          key={optKey}
                          type="button"
                          role="radio"
                          aria-checked={selected}
                          onClick={() => updateChoice(item.id, optKey)}
                          className={`sp-choice-btn flex w-full items-start gap-2.5 rounded-lg border px-3.5 py-2.5 text-left text-sm focus:outline-none focus:ring-2 focus:ring-slate-500 ${
                            selected
                              ? "border-slate-900 bg-slate-900 text-white"
                              : "border-slate-200 bg-slate-50 text-slate-800 hover:bg-slate-100"
                          }`}
                        >
                          <span className="font-mono text-xs font-bold uppercase">
                            {optKey})
                          </span>
                          <span className="flex-1">{item.options[optKey]}</span>
                          {selected && (
                            <span className="text-xs font-semibold">Selected</span>
                          )}
                        </button>
                      );
                    })}
                  </div>
                </fieldset>
              );
            })}
          </div>
        </div>
      )}

      {activeTeil && activeTeil.teil === 4 && (
        <div key={activeTeil.teil} className="sp-enter space-y-4">
          <div className="rounded-xl border border-sky-200 bg-sky-50 px-4 py-2.5 text-xs text-sky-950">
            <strong>How to match:</strong> Click/tap an ad (<code>a</code>–
            <code>f</code> or <code>X</code>) and click a person card, drag an ad
            onto a person, or focus a person card and press keys{" "}
            <code>A–F</code>, <code>X</code>, or <code>Backspace</code>. Each ad{" "}
            <code>a–f</code> can be used once.
          </div>

          <div className="grid grid-cols-1 gap-5 lg:grid-cols-12">
            <div className="space-y-2.5 lg:col-span-6">
              <h3 className="text-sm font-semibold uppercase tracking-wide text-slate-600">
                Advertisements (a–f) &amp; X
              </h3>
              <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-2">
                {activeTeil.ads.map((ad) => {
                  const isSelected = selectedAd === ad.label;
                  const placedPerson = usedAdsInTeil4.get(ad.label);
                  return (
                    <button
                      key={ad.label}
                      type="button"
                      draggable
                      aria-pressed={isSelected}
                      onDragStart={(e) => {
                        e.dataTransfer.setData("text/plain", ad.label);
                        setSelectedAd(ad.label);
                      }}
                      onClick={() =>
                        setSelectedAd((prev) =>
                          prev === ad.label ? null : ad.label,
                        )
                      }
                      className={`rounded-xl border p-3.5 text-left transition focus:outline-none focus:ring-2 focus:ring-slate-500 ${
                        isSelected
                          ? "border-slate-900 bg-slate-900 text-white"
                          : placedPerson
                            ? "border-slate-300 bg-slate-100 text-slate-600"
                            : "border-slate-200 bg-white text-slate-900 hover:bg-slate-50"
                      }`}
                    >
                      <div className="flex items-center justify-between text-xs font-semibold">
                        <span className="uppercase">Ad {ad.label}</span>
                        <span>
                          {isSelected
                            ? "Selected — pick person"
                            : placedPerson
                              ? `Placed: ${placedPerson}`
                              : "Available"}
                        </span>
                      </div>
                      <p className="mt-1 text-sm font-semibold">{ad.title}</p>
                      <p className="mt-1 text-xs opacity-90">{ad.body}</p>
                    </button>
                  );
                })}
              </div>

              <button
                type="button"
                draggable
                aria-pressed={selectedAd === "X"}
                onDragStart={(e) => {
                  e.dataTransfer.setData("text/plain", "X");
                  setSelectedAd("X");
                }}
                onClick={() =>
                  setSelectedAd((prev) => (prev === "X" ? null : "X"))
                }
                className={`w-full rounded-xl border px-4 py-3 text-left text-sm font-semibold transition focus:outline-none focus:ring-2 focus:ring-slate-500 ${
                  selectedAd === "X"
                    ? "border-slate-900 bg-slate-900 text-white"
                    : "border-slate-300 bg-slate-50 text-slate-900 hover:bg-slate-100"
                }`}
              >
                X — No matching ad (passt zu keiner Anzeige)
              </button>
            </div>

            <div className="space-y-3 lg:col-span-6">
              <h3 className="text-sm font-semibold uppercase tracking-wide text-slate-600">
                People &amp; Needs
              </h3>
              {activeTeil.items.map((item, idx) => {
                const assigned = answers[item.id] ?? "";
                return (
                  <div
                    key={item.id}
                    tabIndex={0}
                    role="region"
                    aria-label={`${item.person_name}: ${item.situation}`}
                    onKeyDown={(e) => handlePersonKeyDown(e, item.id)}
                    onDragOver={(e) => e.preventDefault()}
                    onDrop={(e) => {
                      e.preventDefault();
                      const dropped = e.dataTransfer.getData("text/plain");
                      if (dropped) {
                        assignTeil4Match(item.id, dropped);
                      }
                    }}
                    onClick={() => {
                      if (selectedAd) {
                        assignTeil4Match(item.id, selectedAd);
                      }
                    }}
                    className={`rounded-xl border p-4 transition focus:outline-none focus:ring-2 focus:ring-slate-500 ${
                      selectedAd
                        ? "cursor-pointer border-sky-400 bg-sky-50/60"
                        : "border-slate-200 bg-white"
                    }`}
                  >
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <p className="text-sm font-semibold text-slate-900">
                        {idx + 1}. {item.person_name}
                      </p>
                      <div className="flex items-center gap-2">
                        <label
                          htmlFor={`match-${item.id}`}
                          className="sr-only"
                        >
                          Choose ad for {item.person_name}
                        </label>
                        <select
                          id={`match-${item.id}`}
                          value={assigned}
                          onClick={(e) => e.stopPropagation()}
                          onChange={(e) =>
                            assignTeil4Match(item.id, e.target.value)
                          }
                          className="rounded-lg border border-slate-300 bg-white px-2.5 py-1 text-xs font-semibold text-slate-900 focus:outline-none focus:ring-2 focus:ring-slate-400"
                        >
                          <option value="">-- Choose --</option>
                          {activeTeil.ads.map((ad) => (
                            <option key={ad.label} value={ad.label}>
                              Ad {ad.label.toUpperCase()}
                            </option>
                          ))}
                          <option value="X">X (No match)</option>
                        </select>
                        {assigned && (
                          <button
                            type="button"
                            onClick={(e) => {
                              e.stopPropagation();
                              assignTeil4Match(item.id, "");
                            }}
                            className="rounded border border-slate-300 px-2 py-1 text-xs text-slate-700 hover:bg-slate-100"
                          >
                            Clear
                          </button>
                        )}
                      </div>
                    </div>
                    <p className="mt-1.5 text-sm text-slate-700">
                      {item.situation}
                    </p>
                    <p className="mt-2 text-xs font-semibold text-slate-600">
                      Assigned:{" "}
                      {assigned
                        ? assigned === "X"
                          ? "X (No matching ad)"
                          : `Ad ${assigned.toUpperCase()}`
                        : "None yet"}
                    </p>
                  </div>
                );
              })}
            </div>
          </div>
        </div>
      )}

      <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
        <div className="flex gap-2">
          <button
            type="button"
            disabled={activeTeilIndex === 0}
            onClick={() => setActiveTeilIndex((i) => Math.max(0, i - 1))}
            className="rounded-lg border border-slate-300 bg-white px-4 py-2 text-xs font-medium text-slate-800 hover:bg-slate-100 disabled:opacity-40"
          >
            Previous Teil
          </button>
          <button
            type="button"
            disabled={activeTeilIndex >= teile.length - 1}
            onClick={() =>
              setActiveTeilIndex((i) => Math.min(teile.length - 1, i + 1))
            }
            className="rounded-lg border border-slate-300 bg-white px-4 py-2 text-xs font-medium text-slate-800 hover:bg-slate-100 disabled:opacity-40"
          >
            Next Teil
          </button>
        </div>

        <button
          type="button"
          disabled={submitting}
          onClick={() => void handleSubmit()}
          className="rounded-lg bg-slate-900 px-5 py-2.5 text-sm font-semibold text-white hover:bg-slate-800 focus:outline-none focus:ring-2 focus:ring-slate-500 disabled:opacity-50"
        >
          {submitting ? "Submitting..." : "Submit Lesen"}
        </button>
      </div>
    </section>
  );
}
