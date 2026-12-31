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
            <p
              className="text-xs font-semibold uppercase tracking-wide"
              style={{ color: "var(--rz-text-muted)" }}
            >
              Lesen — {result.set_id} ({result.mode})
            </p>
            <h2
              id="lesen-result-heading"
              className="text-xl font-semibold"
              style={{ color: "var(--rz-ink)" }}
            >
              Lesen Result
            </h2>
          </div>
          <button
            type="button"
            onClick={onExitLobby}
            className="rz-btn rz-btn-primary rz-btn-sm"
          >
            Back to Home
          </button>
        </div>

        <div
          role="note"
          className="rounded-xl border px-4 py-3 text-sm font-medium"
          style={{
            backgroundColor: "var(--rz-warning-bg)",
            borderColor: "var(--rz-warning-border)",
            color: "var(--rz-warning)",
          }}
        >
          {result.disclaimer}
        </div>

        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
          <div className="rz-card p-5">
            <p
              className="text-xs font-semibold uppercase tracking-wide"
              style={{ color: "var(--rz-text-muted)" }}
            >
              Raw Score
            </p>
            <p className="mt-1 text-2xl font-bold" style={{ color: "var(--rz-ink)" }}>
              <AnimatedCounter
                value={result.raw_score}
                decimals={0}
                suffix={` / ${result.max_raw}`}
              />
            </p>
          </div>
          <div className="rz-card p-5">
            <p
              className="text-xs font-semibold uppercase tracking-wide"
              style={{ color: "var(--rz-text-muted)" }}
            >
              Scaled Module Score (×1.25)
            </p>
            <p className="mt-1 text-2xl font-bold" style={{ color: "var(--rz-ink)" }}>
              <AnimatedCounter
                value={result.scaled_score}
                decimals={result.scaled_score % 1 === 0 ? 0 : 2}
                suffix={` / ${result.max_scaled}`}
              />
            </p>
          </div>
        </div>

        {result.feedback_hidden ? (
          <div
            className="rounded-xl border p-5 text-sm"
            style={{
              backgroundColor: "var(--rz-surface-subtle)",
              borderColor: "var(--rz-border)",
              color: "var(--rz-text-secondary)",
            }}
          >
            Exam mode active: item-by-item keys and rationales are hidden after
            submission.
          </div>
        ) : (
          <div className="space-y-3">
            <h3
              className="text-sm font-semibold uppercase tracking-wide"
              style={{ color: "var(--rz-text-secondary)" }}
            >
              Per-Item Feedback
            </h3>
            {result.items.map((item) => (
              <div
                key={item.item_id}
                className="rounded-xl border p-4 text-sm"
                style={
                  item.correct
                    ? {
                        backgroundColor: "var(--rz-success-bg)",
                        borderColor: "var(--rz-success-border)",
                        color: "var(--rz-ink)",
                      }
                    : {
                        backgroundColor: "var(--rz-danger-bg)",
                        borderColor: "var(--rz-danger-border)",
                        color: "var(--rz-ink)",
                      }
                }
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="font-semibold" style={{ color: "var(--rz-ink)" }}>
                    Teil {item.teil} — {item.item_id}
                  </span>
                  <span
                    className="rz-badge"
                    style={
                      item.correct
                        ? {
                            backgroundColor: "var(--rz-surface)",
                            borderColor: "var(--rz-success-border)",
                            color: "var(--rz-success)",
                          }
                        : {
                            backgroundColor: "var(--rz-surface)",
                            borderColor: "var(--rz-danger-border)",
                            color: "var(--rz-danger)",
                          }
                    }
                  >
                    {item.correct ? "Correct (+1)" : `Incorrect (${item.flag ?? "wrong"})`}
                  </span>
                </div>
                <p className="mt-1.5 text-xs" style={{ color: "var(--rz-text-secondary)" }}>
                  Your answer:{" "}
                  <strong>{item.user_answer || "(unanswered)"}</strong> |
                  Correct key: <strong>{item.correct_answer}</strong>
                </p>
                <p className="mt-1 text-xs" style={{ color: "var(--rz-ink)" }}>
                  {item.rationale}
                </p>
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
    <section aria-label="Lesen player" className="rz-enter mt-6 space-y-5">
      <div
        className="flex flex-wrap items-center justify-between gap-3 rounded-xl border px-5 py-4"
        style={{
          backgroundColor: "var(--rz-surface-subtle)",
          borderColor: "var(--rz-lesen-border)",
          borderTopWidth: 4,
          borderTopColor: "var(--rz-lesen)",
        }}
      >
        <div>
          <p
            className="text-xs font-semibold uppercase tracking-wider"
            style={{ color: "var(--rz-lesen)" }}
          >
            Lesen — {initialAttempt.set_id} ({initialAttempt.mode} mode)
          </p>
          <h2 className="text-lg font-semibold" style={{ color: "var(--rz-ink)" }}>
            {activeTeil ? `Teil ${activeTeil.teil}: ${activeTeil.title}` : "Lesen"}
          </h2>
        </div>

        <div className="flex flex-wrap items-center gap-2.5 text-xs">
          <span
            className="rz-badge"
            style={{
              backgroundColor: "var(--rz-surface)",
              borderColor: "var(--rz-border)",
              color: "var(--rz-ink)",
            }}
          >
            Answered: {answeredTotal}/{totalItems}
          </span>
          <span
            className={`rz-badge font-mono ${
              initialAttempt.mode !== "practice" && secondsClock <= 300
                ? "rz-timer-urgent"
                : ""
            }`}
            style={
              initialAttempt.mode !== "practice" && secondsClock <= 300
                ? {
                    backgroundColor: "var(--rz-warning-bg)",
                    borderColor: "var(--rz-warning-border)",
                    color: "var(--rz-warning)",
                  }
                : {
                    backgroundColor: "var(--rz-surface)",
                    borderColor: "var(--rz-border)",
                    color: "var(--rz-ink)",
                  }
            }
          >
            {initialAttempt.mode === "practice"
              ? `Time: ${formatClock(secondsClock)}`
              : `Left: ${formatClock(secondsClock)}`}
          </span>
          <span
            className="rz-badge transition-colors"
            style={
              saveStatus === "saved"
                ? {
                    backgroundColor: "var(--rz-success-bg)",
                    borderColor: "var(--rz-success-border)",
                    color: "var(--rz-success)",
                  }
                : {
                    backgroundColor: "var(--rz-surface)",
                    borderColor: "var(--rz-border)",
                    color: "var(--rz-text-muted)",
                  }
            }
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
                className={`rz-btn rz-btn-sm ${
                  isCurrent ? "rz-btn-primary" : "rz-btn-secondary"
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
          className="rz-btn rz-btn-secondary rz-btn-sm"
        >
          Save &amp; exit
        </button>
      </div>

      {submitError && (
        <div
          role="alert"
          className="rounded-xl border px-4 py-3 text-sm"
          style={{
            backgroundColor: "var(--rz-danger-bg)",
            borderColor: "var(--rz-danger-border)",
            color: "var(--rz-danger)",
          }}
        >
          {submitError}
        </div>
      )}

      {activeTeil && activeTeil.teil !== 4 && (
        <div
          key={activeTeil.teil}
          className="rz-enter grid grid-cols-1 gap-5 lg:grid-cols-12"
        >
          <article
            className="rounded-xl border p-5 lg:col-span-6 lg:max-h-[34rem] lg:overflow-y-auto"
            style={{
              backgroundColor: "var(--rz-surface-subtle)",
              borderColor: "var(--rz-border)",
            }}
          >
            <p
              className="text-xs font-semibold uppercase tracking-wide"
              style={{ color: "var(--rz-text-muted)" }}
            >
              {activeTeil.text_type}
            </p>
            <h3 className="mt-1 text-base font-semibold" style={{ color: "var(--rz-ink)" }}>
              {activeTeil.title}
            </h3>
            <p
              className="mt-3 whitespace-pre-line text-sm leading-relaxed"
              style={{ color: "var(--rz-text-secondary)" }}
            >
              {activeTeil.body}
            </p>
          </article>

          <div className="space-y-4 lg:col-span-6">
            {activeTeil.items.map((item, idx) => {
              const currentVal = answers[item.id] ?? "";
              return (
                <fieldset key={item.id} className="rz-card p-4">
                  <legend className="px-1 text-sm font-semibold" style={{ color: "var(--rz-ink)" }}>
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
                          className="rz-choice-btn flex min-h-[44px] w-full items-start gap-2.5 rounded-lg border px-3.5 py-2.5 text-left text-sm"
                          style={
                            selected
                              ? {
                                  backgroundColor: "var(--rz-brand)",
                                  borderColor: "var(--rz-brand)",
                                  color: "var(--rz-brand-fg)",
                                }
                              : {
                                  backgroundColor: "var(--rz-surface-subtle)",
                                  borderColor: "var(--rz-border)",
                                  color: "var(--rz-ink)",
                                }
                          }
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
        <div key={activeTeil.teil} className="rz-enter space-y-4">
          <div
            className="rounded-xl border px-4 py-2.5 text-xs"
            style={{
              backgroundColor: "var(--rz-lesen-bg)",
              borderColor: "var(--rz-lesen-border)",
              color: "var(--rz-lesen)",
            }}
          >
            <strong>How to match:</strong> Click/tap an ad (<code>a</code>–
            <code>f</code> or <code>X</code>) and click a person card, drag an ad
            onto a person, or focus a person card and press keys{" "}
            <code>A–F</code>, <code>X</code>, or <code>Backspace</code>. Each ad{" "}
            <code>a–f</code> can be used once.
          </div>

          <div className="grid grid-cols-1 gap-5 lg:grid-cols-12">
            <div className="space-y-2.5 lg:col-span-6">
              <h3
                className="text-sm font-semibold uppercase tracking-wide"
                style={{ color: "var(--rz-text-secondary)" }}
              >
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
                      className="rounded-xl border p-3.5 text-left transition"
                      style={
                        isSelected
                          ? {
                              backgroundColor: "var(--rz-brand)",
                              borderColor: "var(--rz-brand)",
                              color: "var(--rz-brand-fg)",
                            }
                          : placedPerson
                            ? {
                                backgroundColor: "var(--rz-surface-muted)",
                                borderColor: "var(--rz-border)",
                                color: "var(--rz-text-muted)",
                              }
                            : {
                                backgroundColor: "var(--rz-surface)",
                                borderColor: "var(--rz-border)",
                                color: "var(--rz-ink)",
                              }
                      }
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
                className="min-h-[44px] w-full rounded-xl border px-4 py-3 text-left text-sm font-semibold transition"
                style={
                  selectedAd === "X"
                    ? {
                        backgroundColor: "var(--rz-brand)",
                        borderColor: "var(--rz-brand)",
                        color: "var(--rz-brand-fg)",
                      }
                    : {
                        backgroundColor: "var(--rz-surface-subtle)",
                        borderColor: "var(--rz-border-strong)",
                        color: "var(--rz-ink)",
                      }
                }
              >
                X — No matching ad (passt zu keiner Anzeige)
              </button>
            </div>

            <div className="space-y-3 lg:col-span-6">
              <h3
                className="text-sm font-semibold uppercase tracking-wide"
                style={{ color: "var(--rz-text-secondary)" }}
              >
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
                    className={`rounded-xl border p-4 transition ${
                      selectedAd ? "cursor-pointer" : ""
                    }`}
                    style={
                      selectedAd
                        ? {
                            backgroundColor: "var(--rz-lesen-bg)",
                            borderColor: "var(--rz-lesen)",
                          }
                        : {
                            backgroundColor: "var(--rz-surface)",
                            borderColor: "var(--rz-border)",
                          }
                    }
                  >
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <p className="text-sm font-semibold" style={{ color: "var(--rz-ink)" }}>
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
                          className="rz-input py-1 text-xs font-semibold"
                          style={{ width: "auto" }}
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
                            className="rz-btn rz-btn-secondary rz-btn-sm"
                          >
                            Clear
                          </button>
                        )}
                      </div>
                    </div>
                    <p className="mt-1.5 text-sm" style={{ color: "var(--rz-text-secondary)" }}>
                      {item.situation}
                    </p>
                    <p className="mt-2 text-xs font-semibold" style={{ color: "var(--rz-text-muted)" }}>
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

      <div className="rz-card flex flex-wrap items-center justify-between gap-3 p-4">
        <div className="flex gap-2">
          <button
            type="button"
            disabled={activeTeilIndex === 0}
            onClick={() => setActiveTeilIndex((i) => Math.max(0, i - 1))}
            className="rz-btn rz-btn-secondary rz-btn-sm"
          >
            Previous Teil
          </button>
          <button
            type="button"
            disabled={activeTeilIndex >= teile.length - 1}
            onClick={() =>
              setActiveTeilIndex((i) => Math.min(teile.length - 1, i + 1))
            }
            className="rz-btn rz-btn-secondary rz-btn-sm"
          >
            Next Teil
          </button>
        </div>

        <button
          type="button"
          disabled={submitting}
          onClick={() => void handleSubmit()}
          className="rz-btn rz-btn-primary"
        >
          {submitting ? "Submitting..." : "Submit Lesen"}
        </button>
      </div>
    </section>
  );
}
