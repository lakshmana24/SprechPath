import { useCallback, useEffect, useRef, useState } from "react";
import type {
  AttemptStateResponse,
  AttemptSubmitResult,
  HoerenIconOption,
  HoerenPublicPayload,
} from "../lib/ws";
import { AnimatedCounter, ProgressBar } from "./ui/MotionPrimitives";

interface HoerenPlayerProps {
  initialAttempt: AttemptStateResponse;
  onExitLobby: () => void;
  onMockSubmitted?: () => void;
  ttsVoiceLang?: string;
}

interface BrowserTTSTurn {
  speaker: string;
  gender: string;
  text: string;
}

function formatClock(totalSeconds: number): string {
  const safe = Math.max(0, totalSeconds);
  const mins = Math.floor(safe / 60);
  const secs = safe % 60;
  return `${String(mins).padStart(2, "0")}:${String(secs).padStart(2, "0")}`;
}

function clipIdFor(setId: string, teil: 1 | 2 | 3 | 4, itemId: string): string {
  if (teil === 2) {
    return `hoeren_${setId}_t2`;
  }
  if (teil === 4) {
    return `hoeren_${setId}_t4`;
  }
  return itemId;
}

export function HoerenPlayer({
  initialAttempt,
  onExitLobby,
  onMockSubmitted,
  ttsVoiceLang = "de-DE",
}: HoerenPlayerProps) {
  const payload = initialAttempt.payload as HoerenPublicPayload;
  const teile = payload.teile;
  const pauseBeforeRepeatMs =
    initialAttempt.hoeren_meta?.pause_before_repeat_ms ?? 4000;
  const maxPlaysByClip = initialAttempt.hoeren_meta?.max_plays_by_clip ?? {};

  const [activeTeilIndex, setActiveTeilIndex] = useState(0);
  const [answers, setAnswers] = useState<Record<string, string>>(
    initialAttempt.answers ?? {},
  );
  const [selectedOption, setSelectedOption] = useState<string | null>(null);
  const [playCounts, setPlayCounts] = useState<Record<string, number>>(
    initialAttempt.hoeren_meta?.play_counts ?? {},
  );
  const [loadingClipId, setLoadingClipId] = useState<string | null>(null);
  const [playingClipId, setPlayingClipId] = useState<string | null>(null);
  const [playbackPct, setPlaybackPct] = useState(0);
  const [repeatWait, setRepeatWait] = useState<{
    clipId: string;
    secondsLeft: number;
  } | null>(null);
  const [audioError, setAudioError] = useState<string | null>(null);
  const [ttsNotice, setTtsNotice] = useState<string | null>(null);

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
  const activeAudioRef = useRef<HTMLAudioElement | null>(null);
  const activeBlobUrlRef = useRef<string | null>(null);
  const repeatIntervalRef = useRef<number | null>(null);
  const speechTokenRef = useRef(0);

  useEffect(() => {
    answersRef.current = answers;
  }, [answers]);

  const onMockSubmittedRef = useRef(onMockSubmitted);

  useEffect(() => {
    onMockSubmittedRef.current = onMockSubmitted;
  }, [onMockSubmitted]);

  const stopAudioPlayback = useCallback(() => {
    speechTokenRef.current += 1;
    if (repeatIntervalRef.current !== null) {
      window.clearInterval(repeatIntervalRef.current);
      repeatIntervalRef.current = null;
    }
    setRepeatWait(null);
    if (activeAudioRef.current) {
      const audio = activeAudioRef.current;
      activeAudioRef.current = null;
      audio.ontimeupdate = null;
      audio.onended = null;
      audio.onerror = null;
      try {
        audio.pause();
        audio.removeAttribute("src");
        audio.load();
      } catch {
        // Ignore media teardown errors.
      }
    }
    if (activeBlobUrlRef.current) {
      URL.revokeObjectURL(activeBlobUrlRef.current);
      activeBlobUrlRef.current = null;
    }
    if (typeof window !== "undefined" && "speechSynthesis" in window) {
      window.speechSynthesis.cancel();
    }
    setPlayingClipId(null);
    setPlaybackPct(0);
  }, []);

  useEffect(() => {
    return () => {
      if (saveTimerRef.current !== null) {
        window.clearTimeout(saveTimerRef.current);
      }
      stopAudioPlayback();
    };
  }, [stopAudioPlayback]);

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
      stopAudioPlayback();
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
          err instanceof Error ? err.message : "Could not submit answers.",
        );
      } finally {
        setSubmitting(false);
      }
    },
    [initialAttempt.attempt_id, stopAudioPlayback],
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

  function updateAnswer(itemId: string, value: string) {
    if (result) {
      return;
    }
    const next = { ...answers };
    if (!value) {
      delete next[itemId];
    } else {
      next[itemId] = value;
    }
    setAnswers(next);
    scheduleAutosave(next);
  }

  function maybeScheduleRepeat(clipId: string, usedAfter: number) {
    const maxPlays = maxPlaysByClip[clipId] ?? null;
    if (
      initialAttempt.mode === "practice" ||
      maxPlays !== 2 ||
      usedAfter !== 1 ||
      pauseBeforeRepeatMs <= 0
    ) {
      return;
    }
    let remainingSec = Math.max(1, Math.ceil(pauseBeforeRepeatMs / 1000));
    setRepeatWait({ clipId, secondsLeft: remainingSec });
    if (repeatIntervalRef.current !== null) {
      window.clearInterval(repeatIntervalRef.current);
    }
    repeatIntervalRef.current = window.setInterval(() => {
      remainingSec -= 1;
      if (remainingSec <= 0) {
        if (repeatIntervalRef.current !== null) {
          window.clearInterval(repeatIntervalRef.current);
          repeatIntervalRef.current = null;
        }
        setRepeatWait(null);
        void playClip(clipId);
      } else {
        setRepeatWait({ clipId, secondsLeft: remainingSec });
      }
    }, 1000);
  }

  async function playBrowserFallbackTurns(
    clipId: string,
    turns: BrowserTTSTurn[],
    usedAfter: number,
  ) {
    if (typeof window === "undefined" || !("speechSynthesis" in window)) {
      setAudioError("Browser speech synthesis is unavailable.");
      setPlayingClipId(null);
      return;
    }
    const token = ++speechTokenRef.current;
    setPlayingClipId(clipId);

    for (let idx = 0; idx < turns.length; idx++) {
      if (speechTokenRef.current !== token) {
        return;
      }
      const turn = turns[idx];
      await new Promise<void>((resolve) => {
        const utt = new SpeechSynthesisUtterance(turn.text);
        utt.lang = ttsVoiceLang;
        utt.rate = 0.92;
        utt.pitch = idx % 2 === 0 ? 1.0 : 1.1;
        utt.onend = () => resolve();
        utt.onerror = () => resolve();
        window.speechSynthesis.speak(utt);
      });
    }
    if (speechTokenRef.current === token) {
      setPlayingClipId(null);
      maybeScheduleRepeat(clipId, usedAfter);
    }
  }

  async function playClip(clipId: string) {
    if (loadingClipId) {
      return;
    }
    stopAudioPlayback();
    setAudioError(null);
    setLoadingClipId(clipId);

    try {
      const res = await fetch(
        `/api/attempts/${initialAttempt.attempt_id}/audio/${encodeURIComponent(clipId)}`,
        { credentials: "include" },
      );

      if (res.status === 403) {
        const body = (await res.json().catch(() => ({}))) as { detail?: string };
        const maxPlays = maxPlaysByClip[clipId] ?? 1;
        if (typeof maxPlays === "number") {
          setPlayCounts((prev) => ({ ...prev, [clipId]: maxPlays }));
        }
        setAudioError(body.detail ?? "No plays remaining for this audio clip.");
        return;
      }

      if (!res.ok) {
        const body = (await res.json().catch(() => ({}))) as { detail?: string };
        throw new Error(body.detail ?? "Could not load audio clip.");
      }

      const contentType = res.headers.get("content-type") ?? "";
      if (contentType.includes("application/json")) {
        const data = (await res.json()) as {
          mode: string;
          plays_used: number;
          fallback_reason?: string | null;
          turns: BrowserTTSTurn[];
        };
        setPlayCounts((prev) => ({ ...prev, [clipId]: data.plays_used }));
        if (data.fallback_reason) {
          setTtsNotice(data.fallback_reason);
        }
        setLoadingClipId(null);
        await playBrowserFallbackTurns(clipId, data.turns, data.plays_used);
        return;
      }

      const usedHeader = Number(res.headers.get("X-Plays-Used") ?? "0");
      const nextUsed =
        Number.isFinite(usedHeader) && usedHeader > 0
          ? usedHeader
          : (playCounts[clipId] ?? 0) + 1;
      const blob = await res.blob();
      const blobUrl = URL.createObjectURL(blob);
      activeBlobUrlRef.current = blobUrl;

      const audio = new Audio(blobUrl);
      activeAudioRef.current = audio;
      setPlayCounts((prev) => ({ ...prev, [clipId]: nextUsed }));
      setPlayingClipId(clipId);
      setPlaybackPct(0);

      audio.ontimeupdate = () => {
        if (audio.duration && Number.isFinite(audio.duration)) {
          setPlaybackPct(
            Math.min(100, Math.round((audio.currentTime / audio.duration) * 100)),
          );
        }
      };

      audio.onended = () => {
        if (activeAudioRef.current === audio) {
          activeAudioRef.current = null;
        }
        if (activeBlobUrlRef.current === blobUrl) {
          URL.revokeObjectURL(blobUrl);
          activeBlobUrlRef.current = null;
        }
        setPlayingClipId(null);
        setPlaybackPct(0);
        maybeScheduleRepeat(clipId, nextUsed);
      };
      audio.onerror = () => {
        setPlayingClipId(null);
        setAudioError("Audio playback failed in the browser.");
      };
      await audio.play();
    } catch (err) {
      setAudioError(
        err instanceof Error ? err.message : "Could not load audio clip.",
      );
      setPlayingClipId(null);
    } finally {
      setLoadingClipId(null);
    }
  }

  function renderPlayControl(clipId: string, label: string) {
    const used = playCounts[clipId] ?? 0;
    const maxPlays = maxPlaysByClip[clipId] ?? null;
    const remaining =
      maxPlays === null ? null : Math.max(0, maxPlays - used);
    const isPlaying = playingClipId === clipId;
    const isLoading = loadingClipId === clipId;
    const exhausted = remaining !== null && remaining <= 0;
    const ringCircumference = 81.68;
    const ringPct = isPlaying ? playbackPct : 0;
    const ringOffset = ringCircumference * (1 - ringPct / 100);

    return (
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-200 bg-slate-50 px-3.5 py-2.5">
        <div className="flex flex-wrap items-center gap-3">
          <button
            type="button"
            disabled={isLoading || (!isPlaying && exhausted) || Boolean(result)}
            onClick={() => {
              if (isPlaying) {
                stopAudioPlayback();
              } else {
                void playClip(clipId);
              }
            }}
            aria-label={
              isPlaying
                ? `Stop ${label}`
                : used > 0 && remaining !== 0
                  ? `Play again (${label})`
                  : `Play ${label}`
            }
            className={`rz-choice-btn inline-flex min-h-[44px] items-center gap-2.5 rounded-lg px-3.5 py-2 text-xs font-semibold disabled:cursor-not-allowed disabled:opacity-50 ${
              isPlaying
                ? "bg-rose-700 text-white hover:bg-rose-600"
                : "bg-slate-900 text-white hover:bg-slate-800"
            }`}
          >
            <svg
              viewBox="0 0 32 32"
              className="h-7 w-7 shrink-0"
              aria-hidden="true"
            >
              <circle
                cx="16"
                cy="16"
                r="13"
                fill="none"
                stroke="currentColor"
                strokeOpacity="0.25"
                strokeWidth="2.5"
              />
              <circle
                cx="16"
                cy="16"
                r="13"
                fill="none"
                stroke="currentColor"
                strokeWidth="2.5"
                strokeDasharray={ringCircumference}
                strokeDashoffset={ringOffset}
                strokeLinecap="round"
                transform="rotate(-90 16 16)"
              />
              {isPlaying ? (
                <rect x="12" y="12" width="8" height="8" rx="1" fill="currentColor" />
              ) : (
                <polygon points="13,11 22,16 13,21" fill="currentColor" />
              )}
            </svg>
            <span>
              {isLoading
                ? "Loading..."
                : isPlaying
                  ? "Stop audio"
                  : used > 0 && remaining !== 0
                    ? `Play again (${label})`
                    : `Play ${label}`}
            </span>
          </button>

          <div
            className="flex h-6 items-end gap-1 px-1"
            aria-hidden="true"
            title={isPlaying ? "Audio playing" : "Audio idle"}
          >
            {[0, 120, 240, 80, 180, 300].map((delayMs, idx) => (
              <span
                key={idx}
                className={`w-1 rounded-full ${
                  isPlaying
                    ? "rz-wave-bar-auto h-5 bg-sky-600"
                    : "h-1.5 bg-slate-300"
                }`}
                style={
                  isPlaying ? { animationDelay: `${delayMs}ms` } : undefined
                }
              />
            ))}
          </div>

          {repeatWait?.clipId === clipId && (
            <div className="flex flex-wrap items-center gap-2 text-xs text-sky-900">
              <span>
                Pause before repeat: <strong>{repeatWait.secondsLeft}s</strong>
              </span>
              <button
                type="button"
                onClick={() => void playClip(clipId)}
                className="rounded border border-sky-300 bg-white px-2.5 py-1 font-medium text-sky-900 hover:bg-sky-100"
              >
                Play now
              </button>
              <button
                type="button"
                onClick={stopAudioPlayback}
                className="rounded border border-slate-300 bg-white px-2.5 py-1 font-medium text-slate-700 hover:bg-slate-100"
              >
                Cancel
              </button>
            </div>
          )}
        </div>

        <div className="flex items-center gap-2">
          {maxPlays !== null && (
            <span className="flex items-center gap-1" aria-hidden="true">
              {Array.from({ length: maxPlays }, (_, idx) => {
                const dotRemaining = idx < (remaining ?? 0);
                return (
                  <span
                    key={idx}
                    className={`h-2.5 w-2.5 rounded-full border ${
                      dotRemaining
                        ? "border-emerald-600 bg-emerald-500"
                        : "border-slate-400 bg-transparent"
                    }`}
                  />
                );
              })}
            </span>
          )}
          <span
            className={`rounded-full border px-2.5 py-0.5 text-xs font-medium ${
              exhausted
                ? "border-slate-300 bg-slate-200 text-slate-600"
                : remaining === 1
                  ? "border-amber-300 bg-amber-50 text-amber-900"
                  : "border-emerald-300 bg-emerald-50 text-emerald-900"
            }`}
          >
            {remaining === null
              ? `Practice · played ${used}×`
              : `${remaining} of ${maxPlays} play(s) left`}
          </span>
        </div>
      </div>
    );
  }

  const totalItems = teile.reduce((acc, t) => acc + t.items.length, 0);
  const answeredCount = teile.reduce(
    (acc, t) =>
      acc + t.items.filter((it) => Boolean((answers[it.id] ?? "").trim())).length,
    0,
  );
  const activeTeil = teile[activeTeilIndex] ?? teile[0];

  const teil2DuplicateLetters = new Set<string>();
  if (activeTeil?.teil === 2) {
    const counts = new Map<string, number>();
    for (const item of activeTeil.items) {
      const val = (answers[item.id] ?? "").trim().toLowerCase();
      if (val) {
        counts.set(val, (counts.get(val) ?? 0) + 1);
      }
    }
    for (const [letter, count] of counts.entries()) {
      if (count > 1) {
        teil2DuplicateLetters.add(letter);
      }
    }
  }

  return (
    <section className="rz-enter mt-6 space-y-5" aria-label="Hören practice player">
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-200 bg-slate-900 px-5 py-4 text-white">
        <div>
          <p className="text-xs font-medium uppercase tracking-wider text-slate-300">
            Hören · {initialAttempt.set_id} ·{" "}
            {initialAttempt.mode === "practice" ? "Practice Mode" : "Exam Mode"}
          </p>
          <h2 className="text-lg font-semibold">
            Teil {activeTeil?.teil ?? 1} — Goethe-Zertifikat A2 Format
          </h2>
        </div>

        <div className="flex flex-wrap items-center gap-3 text-xs">
          <span className="rounded-full bg-slate-800 px-3 py-1 font-medium text-slate-100">
            Answered: {answeredCount}/{totalItems}
          </span>
          <span
            className={`rounded-full px-3 py-1 font-mono ${
              initialAttempt.mode !== "practice" && secondsClock <= 300
                ? "rz-timer-urgent bg-amber-600 text-white"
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
          value={answeredCount}
          max={totalItems}
          label="Hören Progress"
        />
      )}

      <div className="rounded-xl border border-sky-200 bg-sky-50 px-4 py-2.5 text-xs text-sky-900">
        <strong>Format note:</strong> Official Goethe-Zertifikat A2 Hören Teil 2
        and Teil 3 use pictures; Rumzhi uses icons with short German labels
        as an accessible substitute. Practice estimate only, not an official
        result.
      </div>

      {ttsNotice && (
        <div className="rounded-xl border border-amber-200 bg-amber-50 px-4 py-2.5 text-xs text-amber-900">
          {ttsNotice}
        </div>
      )}

      {audioError && (
        <div
          role="alert"
          className="rounded-xl border border-rose-300 bg-rose-50 px-4 py-3 text-sm text-rose-800"
        >
          {audioError}
        </div>
      )}

      {result && (
        <div className="space-y-4 rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
          <div className="flex flex-wrap items-center justify-between gap-4 border-b border-slate-200 pb-4">
            <div>
              <h3 className="text-lg font-semibold text-slate-900">
                Hören Result ({result.mode === "practice" ? "Practice" : "Exam"})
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
                  decimals={0}
                  suffix={` / ${result.max_raw} (×1.25 scale)`}
                />
              </p>
            </div>
          </div>

          {result.feedback_hidden ? (
            <p className="rounded-lg border border-slate-200 bg-slate-50 px-4 py-3 text-sm text-slate-700">
              Exam mode hides item-by-item rationales. Any incorrect answers were
              added to your mistake bank.
            </p>
          ) : (
            <div className="space-y-2.5">
              {result.items.map((item) => (
                <div
                  key={item.item_id}
                  className={`rounded-lg border px-4 py-3 text-sm ${
                    item.correct
                      ? "border-emerald-200 bg-emerald-50/60"
                      : "border-rose-200 bg-rose-50/60"
                  }`}
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="font-semibold text-slate-900">
                      Teil {item.teil} · {item.item_id}
                    </span>
                    <span
                      className={`rounded px-2 py-0.5 text-xs font-semibold ${
                        item.correct
                          ? "bg-emerald-100 text-emerald-900"
                          : "bg-rose-100 text-rose-900"
                      }`}
                    >
                      {item.correct
                        ? "Correct (1 pt)"
                        : item.flag === "double_used_option"
                          ? "Duplicate option (0 pts)"
                          : item.flag === "unanswered"
                            ? "Unanswered (0 pts)"
                            : "Incorrect (0 pts)"}
                    </span>
                  </div>
                  <p className="mt-1 text-xs text-slate-700">
                    Your answer:{" "}
                    <strong>{item.user_answer || "(none)"}</strong> · Key:{" "}
                    <strong>{item.correct_answer}</strong>
                  </p>
                  <p className="mt-1 text-xs text-slate-600">{item.rationale}</p>
                </div>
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

      {!result && (
        <>
          <div className="flex flex-wrap gap-2" role="tablist" aria-label="Hören parts">
            {teile.map((t, idx) => {
              const partAnswered = t.items.filter((it) =>
                Boolean((answers[it.id] ?? "").trim()),
              ).length;
              const active = idx === activeTeilIndex;
              return (
                <button
                  key={t.teil}
                  type="button"
                  role="tab"
                  aria-selected={active}
                  onClick={() => {
                    setActiveTeilIndex(idx);
                    setSelectedOption(null);
                  }}
                  className={`rounded-lg border px-3.5 py-2 text-xs font-semibold transition focus:outline-none focus:ring-2 focus:ring-slate-500 ${
                    active
                      ? "border-slate-900 bg-slate-900 text-white"
                      : "border-slate-300 bg-white text-slate-700 hover:bg-slate-100"
                  }`}
                >
                  Teil {t.teil} ({partAnswered}/{t.items.length})
                </button>
              );
            })}
          </div>

          {activeTeil && activeTeil.teil === 1 && (
            <div key={activeTeil.teil} className="rz-enter space-y-4">
              {activeTeil.items.map((item, idx) => {
                const cid = clipIdFor(payload.set_id, 1, item.id);
                const chosen = answers[item.id] ?? "";
                return (
                  <div
                    key={item.id}
                    className="space-y-3 rounded-xl border border-slate-200 bg-white p-5 shadow-sm"
                  >
                    {renderPlayControl(cid, `Announcement ${idx + 1}`)}
                    <p className="text-sm font-semibold text-slate-900">
                      {idx + 1}. {item.prompt}
                    </p>
                    <div className="space-y-1.5">
                      {(["a", "b", "c"] as const).map((letter) => (
                        <button
                          key={letter}
                          type="button"
                          onClick={() => updateAnswer(item.id, letter)}
                          aria-pressed={chosen === letter}
                          className={`rz-choice-btn flex w-full items-start gap-2.5 rounded-lg border px-3 py-2 text-left text-xs focus:outline-none focus:ring-2 focus:ring-slate-500 ${
                            chosen === letter
                              ? "border-slate-900 bg-slate-900 text-white"
                              : "border-slate-200 bg-slate-50 text-slate-800 hover:bg-slate-100"
                          }`}
                        >
                          <span className="font-bold uppercase">{letter})</span>
                          <span>{item.options[letter]}</span>
                        </button>
                      ))}
                    </div>
                  </div>
                );
              })}
            </div>
          )}

          {activeTeil && activeTeil.teil === 2 && (
            <div
              key={activeTeil.teil}
              className="rz-enter space-y-4 rounded-xl border border-slate-200 bg-white p-5 shadow-sm"
            >
              <div>
                <h3 className="text-base font-semibold text-slate-900">
                  {activeTeil.title}
                </h3>
                <p className="mt-1 text-xs text-slate-600">
                  Listen once. Match each question to a unique option (a–i). Tap
                  an option card then tap a question, or choose from the menu.
                </p>
              </div>

              {renderPlayControl(
                clipIdFor(payload.set_id, 2, ""),
                "Conversation",
              )}

              {teil2DuplicateLetters.size > 0 && (
                <div
                  role="alert"
                  className="rounded-lg border border-amber-300 bg-amber-50 px-4 py-2.5 text-xs text-amber-900"
                >
                  Option(s){" "}
                  <strong>
                    {Array.from(teil2DuplicateLetters)
                      .map((l) => l.toUpperCase())
                      .join(", ")}
                  </strong>{" "}
                  are selected more than once. Each option may be used at most
                  once.
                </div>
              )}

              <div className="grid grid-cols-1 gap-5 lg:grid-cols-12">
                <div className="space-y-2 lg:col-span-6">
                  <p className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                    Options (a–i)
                  </p>
                  <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
                    {(
                      Object.entries(activeTeil.options) as [
                        string,
                        HoerenIconOption,
                      ][]
                    ).map(([letter, opt]) => {
                      const active = selectedOption === letter;
                      const usedCount = activeTeil.items.filter(
                        (it) => answers[it.id] === letter,
                      ).length;
                      return (
                        <button
                          key={letter}
                          type="button"
                          onClick={() =>
                            setSelectedOption((prev) =>
                              prev === letter ? null : letter,
                            )
                          }
                          aria-pressed={active}
                          className={`flex items-center gap-2 rounded-lg border px-3 py-2 text-left text-xs transition focus:outline-none focus:ring-2 focus:ring-slate-500 ${
                            active
                              ? "border-sky-600 bg-sky-50 ring-2 ring-sky-200"
                              : usedCount > 0
                                ? "border-slate-300 bg-slate-50"
                                : "border-slate-200 bg-white hover:bg-slate-50"
                          }`}
                        >
                          <span className="text-base" aria-hidden="true">
                            {opt.icon}
                          </span>
                          <span className="font-bold uppercase text-slate-700">
                            {letter})
                          </span>
                          <span className="flex-1 text-slate-900">
                            {opt.label}
                          </span>
                        </button>
                      );
                    })}
                  </div>
                </div>

                <div className="space-y-3 lg:col-span-6">
                  <p className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                    Questions
                  </p>
                  {activeTeil.items.map((item, idx) => {
                    const chosen = answers[item.id] ?? "";
                    const isDup =
                      Boolean(chosen) &&
                      teil2DuplicateLetters.has(chosen.toLowerCase());
                    return (
                      <div
                        key={item.id}
                        className={`rounded-lg border p-3 ${
                          isDup
                            ? "border-amber-300 bg-amber-50/50"
                            : "border-slate-200 bg-slate-50"
                        }`}
                      >
                        <p className="text-xs font-semibold text-slate-900">
                          {idx + 1}. {item.prompt}
                        </p>
                        <div className="mt-2 flex flex-wrap items-center gap-2">
                          <select
                            aria-label={`Answer for ${item.prompt}`}
                            value={chosen}
                            onChange={(e) =>
                              updateAnswer(item.id, e.target.value)
                            }
                            className="flex-1 rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs text-slate-900 focus:outline-none focus:ring-2 focus:ring-slate-500"
                          >
                            <option value="">-- Choose a–i --</option>
                            {Object.entries(activeTeil.options).map(
                              ([letter, opt]) => (
                                <option key={letter} value={letter}>
                                  {letter.toUpperCase()} — {opt.icon} {opt.label}
                                </option>
                              ),
                            )}
                          </select>

                          {selectedOption && (
                            <button
                              type="button"
                              onClick={() => {
                                updateAnswer(item.id, selectedOption);
                                setSelectedOption(null);
                              }}
                              className="rounded-lg border border-sky-400 bg-sky-50 px-2.5 py-1.5 text-xs font-semibold text-sky-900 hover:bg-sky-100"
                            >
                              Place {selectedOption.toUpperCase()}
                            </button>
                          )}
                        </div>
                      </div>
                    );
                  })}
                </div>
              </div>
            </div>
          )}

          {activeTeil && activeTeil.teil === 3 && (
            <div key={activeTeil.teil} className="rz-enter space-y-4">
              {activeTeil.items.map((item, idx) => {
                const cid = clipIdFor(payload.set_id, 3, item.id);
                const chosen = answers[item.id] ?? "";
                return (
                  <div
                    key={item.id}
                    className="space-y-3 rounded-xl border border-slate-200 bg-white p-5 shadow-sm"
                  >
                    {renderPlayControl(cid, `Dialogue ${idx + 1}`)}
                    <p className="text-sm font-semibold text-slate-900">
                      {idx + 1}. {item.prompt}
                    </p>
                    <div className="grid grid-cols-1 gap-2 sm:grid-cols-3">
                      {(["a", "b", "c"] as const).map((letter) => {
                        const opt = item.options[letter];
                        return (
                          <button
                            key={letter}
                            type="button"
                            onClick={() => updateAnswer(item.id, letter)}
                            aria-pressed={chosen === letter}
                            className={`rz-choice-btn flex items-center gap-2 rounded-lg border px-3 py-2.5 text-left text-xs focus:outline-none focus:ring-2 focus:ring-slate-500 ${
                              chosen === letter
                                ? "border-slate-900 bg-slate-900 text-white"
                                : "border-slate-200 bg-slate-50 text-slate-800 hover:bg-slate-100"
                            }`}
                          >
                            <span className="text-lg" aria-hidden="true">
                              {opt.icon}
                            </span>
                            <div>
                              <span className="font-bold uppercase">
                                {letter}){" "}
                              </span>
                              <span>{opt.label}</span>
                            </div>
                          </button>
                        );
                      })}
                    </div>
                  </div>
                );
              })}
            </div>
          )}

          {activeTeil && activeTeil.teil === 4 && (
            <div
              key={activeTeil.teil}
              className="rz-enter space-y-4 rounded-xl border border-slate-200 bg-white p-5 shadow-sm"
            >
              <div>
                <h3 className="text-base font-semibold text-slate-900">
                  {activeTeil.title}
                </h3>
                <p className="mt-1 text-xs text-slate-600">
                  Radio interview (2 plays). Decide whether each statement is
                  Richtig or Falsch.
                </p>
              </div>

              {renderPlayControl(
                clipIdFor(payload.set_id, 4, ""),
                "Radio Interview",
              )}

              <div className="space-y-3">
                {activeTeil.items.map((item, idx) => {
                  const chosen = answers[item.id] ?? "";
                  return (
                    <div
                      key={item.id}
                      className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-slate-200 bg-slate-50 px-4 py-3"
                    >
                      <p className="flex-1 text-sm text-slate-900">
                        {idx + 1}. {item.statement}
                      </p>
                      <div className="flex gap-2">
                        {(["richtig", "falsch"] as const).map((choice) => (
                          <button
                            key={choice}
                            type="button"
                            aria-pressed={chosen === choice}
                            onClick={() => updateAnswer(item.id, choice)}
                            className={`rz-choice-btn rounded-lg border px-3 py-1.5 text-xs font-semibold capitalize focus:outline-none focus:ring-2 focus:ring-slate-500 ${
                              chosen === choice
                                ? "border-slate-900 bg-slate-900 text-white"
                                : "border-slate-300 bg-white text-slate-800 hover:bg-slate-100"
                            }`}
                          >
                            {choice}
                          </button>
                        ))}
                      </div>
                    </div>
                  );
                })}
              </div>
            </div>
          )}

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
                disabled={activeTeilIndex === 0}
                onClick={() => setActiveTeilIndex((i) => Math.max(0, i - 1))}
                className="rounded-lg border border-slate-300 bg-white px-3.5 py-2 text-xs font-medium text-slate-800 hover:bg-slate-100 disabled:opacity-40"
              >
                Previous Teil
              </button>
              <button
                type="button"
                disabled={activeTeilIndex >= teile.length - 1}
                onClick={() =>
                  setActiveTeilIndex((i) => Math.min(teile.length - 1, i + 1))
                }
                className="rounded-lg border border-slate-300 bg-white px-3.5 py-2 text-xs font-medium text-slate-800 hover:bg-slate-100 disabled:opacity-40"
              >
                Next Teil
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
                {submitting ? "Submitting..." : "Submit Hören"}
              </button>
            </div>
          </div>
        </>
      )}
    </section>
  );
}
