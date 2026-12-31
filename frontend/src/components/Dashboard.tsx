import { useCallback, useEffect, useState } from "react";
import { formatDateTimeInZone } from "../lib/time";
import { UI_STRINGS } from "../lib/strings";
import type {
  MistakeRetryItem,
  MistakeRetrySubmitResult,
  ProgressDashboardData,
  ProgressSkillEntry,
  PublicExamProfile,
} from "../lib/ws";
import { Tooltip } from "./ui";

interface AllExamsActivityData {
  streak_days: number;
  active_days_last_7: number;
  active_days_total: number;
  total_practice_minutes: number;
  session_count: number;
  exams: {
    profile_id: string;
    display_name: string;
    short_label: string;
    is_active: boolean;
    session_count: number;
    unreviewed_mistakes: number;
    last_practice_date: string | null;
  }[];
}

interface DashboardProps {
  profileId: string;
  profile?: PublicExamProfile | null;
  profileLabel?: string;
  timeZone?: string | null;
  onBackToLobby: () => void;
  onOpenMock: (mockId: string) => void;
}

const SKILL_META: {
  key: "lesen" | "hoeren" | "schreiben" | "sprechen";
  label: string;
  accentVar: string;
}[] = [
  { key: "lesen", label: "Lesen", accentVar: "var(--rz-lesen)" },
  { key: "hoeren", label: "Hören", accentVar: "var(--rz-hoeren)" },
  { key: "schreiben", label: "Schreiben", accentVar: "var(--rz-schreiben)" },
  { key: "sprechen", label: "Sprechen (Estimate)", accentVar: "var(--rz-sprechen)" },
];

function ScoreMiniBars({
  entries,
  accentVar,
}: {
  entries: ProgressSkillEntry[];
  accentVar: string;
}) {
  const recent = entries.slice(-6);
  if (recent.length === 0) {
    return (
      <p className="mt-2 text-xs" style={{ color: "var(--rz-text-muted)" }}>
        No completed runs yet.
      </p>
    );
  }
  return (
    <div
      className="mt-3 flex h-12 items-end gap-1.5"
      aria-label="Recent score trend out of 25"
    >
      {recent.map((entry, idx) => {
        const val = typeof entry.scaled_score === "number" ? entry.scaled_score : 0;
        const pct = Math.max(8, Math.min(100, Math.round((val / 25) * 100)));
        return (
          <div
            key={`${entry.date}-${idx}`}
            title={`${val}/25`}
            className="flex flex-1 flex-col items-center justify-end gap-1"
          >
            <div
              className="w-full rounded-t"
              style={{ height: `${pct}%`, backgroundColor: accentVar }}
            />
            <span
              className="text-[10px] font-medium"
              style={{ color: "var(--rz-text-muted)" }}
            >
              {val}
            </span>
          </div>
        );
      })}
    </div>
  );
}

export function Dashboard({
  profileId,
  profile = null,
  profileLabel,
  timeZone,
  onBackToLobby,
  onOpenMock,
}: DashboardProps) {
  const skillLabel = (
    key: "lesen" | "hoeren" | "schreiben" | "sprechen",
    fallback: string,
  ) => profile?.modules[key]?.display_name || profile?.modules[key]?.label || fallback;
  const activeSkills = SKILL_META.map((s) => ({
    ...s,
    label:
      s.key === "sprechen"
        ? `${skillLabel(s.key, "Speaking")} (Estimate)`
        : skillLabel(s.key, s.label),
  }));
  const [viewScope, setViewScope] = useState<"active" | "all">("active");
  const [data, setData] = useState<ProgressDashboardData | null>(null);
  const [allData, setAllData] = useState<AllExamsActivityData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [retryOpen, setRetryOpen] = useState(false);
  const [retryItems, setRetryItems] = useState<MistakeRetryItem[]>([]);
  const [retryAnswers, setRetryAnswers] = useState<Record<string, string>>({});
  const [acknowledgedIds, setAcknowledgedIds] = useState<number[]>([]);
  const [retryResult, setRetryResult] =
    useState<MistakeRetrySubmitResult | null>(null);
  const [retryLoading, setRetryLoading] = useState(false);
  const [retryError, setRetryError] = useState<string | null>(null);
  const [flippedMistakeId, setFlippedMistakeId] = useState<number | null>(null);

  const loadDashboard = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [activeRes, allRes] = await Promise.all([
        fetch(`/api/progress?profile=${encodeURIComponent(profileId)}`, {
          credentials: "include",
        }),
        fetch("/api/progress/all", { credentials: "include" }),
      ]);
      if (!activeRes.ok) {
        throw new Error(`HTTP ${activeRes.status}`);
      }
      const json = (await activeRes.json()) as ProgressDashboardData;
      setData(json);
      if (allRes.ok) {
        setAllData((await allRes.json()) as AllExamsActivityData);
      }
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Could not load progress dashboard.",
      );
    } finally {
      setLoading(false);
    }
  }, [profileId]);

  useEffect(() => {
    void loadDashboard();
  }, [loadDashboard]);

  async function openRetryDeck() {
    setRetryLoading(true);
    setRetryError(null);
    setRetryResult(null);
    setRetryAnswers({});
    setAcknowledgedIds([]);
    try {
      const res = await fetch(
        `/api/mistakes/retry?limit=12&profile=${encodeURIComponent(profileId)}`,
        {
          credentials: "include",
        },
      );
      if (!res.ok) {
        throw new Error(`HTTP ${res.status}`);
      }
      const json = (await res.json()) as { items: MistakeRetryItem[] };
      setRetryItems(json.items);
      setRetryOpen(true);
    } catch (err) {
      setRetryError(
        err instanceof Error ? err.message : "Could not load mistake retry set.",
      );
    } finally {
      setRetryLoading(false);
    }
  }

  async function handleSubmitRetry() {
    setRetryLoading(true);
    setRetryError(null);
    try {
      const res = await fetch("/api/mistakes/retry", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        credentials: "include",
        body: JSON.stringify({
          answers: retryAnswers,
          reviewed_ids: acknowledgedIds,
        }),
      });
      if (!res.ok) {
        throw new Error(`HTTP ${res.status}`);
      }
      const json = (await res.json()) as MistakeRetrySubmitResult;
      setRetryResult(json);
      await loadDashboard();
    } catch (err) {
      setRetryError(
        err instanceof Error ? err.message : "Could not submit retry answers.",
      );
    } finally {
      setRetryLoading(false);
    }
  }

  return (
    <section aria-labelledby="dashboard-heading" className="rz-enter mt-6 space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <p
            className="text-xs font-semibold uppercase tracking-wide"
            style={{ color: "var(--rz-text-muted)" }}
          >
            Learning Progress &amp; Mistake Bank
          </p>
          <h2
            id="dashboard-heading"
            className="text-xl font-semibold"
            style={{ color: "var(--rz-ink)" }}
          >
            {profileLabel
              ? `Your ${profileLabel} Practice Overview`
              : "Your Practice Overview"}
          </h2>
          <p className="mt-0.5 text-xs" style={{ color: "var(--rz-text-muted)" }}>
            {profile?.disclaimer_text ||
              profile?.non_affiliation_notice ||
              UI_STRINGS.disclaimerShort}
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <div
            role="group"
            aria-label="Dashboard scope"
            className="inline-flex rounded-xl border p-1"
            style={{
              backgroundColor: "var(--rz-surface-muted)",
              borderColor: "var(--rz-border)",
            }}
          >
            <button
              type="button"
              aria-pressed={viewScope === "active"}
              onClick={() => setViewScope("active")}
              className={`rz-btn rz-btn-sm ${viewScope === "active" ? "rz-btn-primary" : "rz-btn-ghost"
                }`}
            >
              Active exam
            </button>
            <button
              type="button"
              aria-pressed={viewScope === "all"}
              onClick={() => setViewScope("all")}
              className={`rz-btn rz-btn-sm ${viewScope === "all" ? "rz-btn-primary" : "rz-btn-ghost"
                }`}
            >
              All exams
            </button>
          </div>
          <button
            type="button"
            onClick={onBackToLobby}
            className="rz-btn rz-btn-secondary rz-btn-sm"
          >
            Back to Home
          </button>
        </div>
      </div>

      {loading && (
        <div
          className="rounded-xl border p-5 text-sm"
          style={{
            backgroundColor: "var(--rz-surface-subtle)",
            borderColor: "var(--rz-border)",
            color: "var(--rz-text-secondary)",
          }}
        >
          Loading progress data...
        </div>
      )}

      {error && (
        <div
          role="alert"
          className="rounded-xl border p-4 text-sm"
          style={{
            backgroundColor: "var(--rz-danger-bg)",
            borderColor: "var(--rz-danger-border)",
            color: "var(--rz-danger)",
          }}
        >
          {error}
        </div>
      )}

      {viewScope === "all" && allData && (
        <div className="space-y-6">
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <div className="rz-card p-4">
              <p
                className="text-xs font-semibold uppercase"
                style={{ color: "var(--rz-text-muted)" }}
              >
                Streak
              </p>
              <p className="mt-1 text-xl font-bold" style={{ color: "var(--rz-ink)" }}>
                {allData.streak_days} day{allData.streak_days === 1 ? "" : "s"}
              </p>
            </div>
            <div className="rz-card p-4">
              <p
                className="text-xs font-semibold uppercase"
                style={{ color: "var(--rz-text-muted)" }}
              >
                Active days
              </p>
              <p className="mt-1 text-xl font-bold" style={{ color: "var(--rz-ink)" }}>
                {allData.active_days_total} total ({allData.active_days_last_7} in 7d)
              </p>
            </div>
            <div className="rz-card p-4">
              <p
                className="text-xs font-semibold uppercase"
                style={{ color: "var(--rz-text-muted)" }}
              >
                Total practice time
              </p>
              <p className="mt-1 text-xl font-bold" style={{ color: "var(--rz-ink)" }}>
                {allData.total_practice_minutes} min
              </p>
            </div>
            <div className="rz-card p-4">
              <p
                className="text-xs font-semibold uppercase"
                style={{ color: "var(--rz-text-muted)" }}
              >
                Session count
              </p>
              <p className="mt-1 text-xl font-bold" style={{ color: "var(--rz-ink)" }}>
                {allData.session_count}
              </p>
            </div>
          </div>

          <div className="space-y-3">
            <h3
              className="text-sm font-semibold uppercase tracking-wide"
              style={{ color: "var(--rz-text-secondary)" }}
            >
              Enrolled exams (activity only)
            </h3>
            <p className="text-xs" style={{ color: "var(--rz-text-muted)" }}>
              Scores from different exams are never combined.
            </p>
            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
              {allData.exams.map((ex) => (
                <div key={ex.profile_id} className="rz-card p-4">
                  <div className="flex items-center justify-between gap-2">
                    <p className="text-sm font-bold" style={{ color: "var(--rz-ink)" }}>
                      {ex.display_name}
                    </p>
                    {ex.is_active && (
                      <span
                        className="rz-badge"
                        style={{
                          backgroundColor: "var(--rz-brand-soft)",
                          color: "var(--rz-brand-soft-text)",
                          borderColor: "var(--rz-brand-border)",
                        }}
                      >
                        Active
                      </span>
                    )}
                  </div>
                  <p className="mt-2 text-xs" style={{ color: "var(--rz-text-secondary)" }}>
                    Sessions: {ex.session_count} · Mistakes due: {ex.unreviewed_mistakes}
                  </p>
                  <p className="mt-0.5 text-xs" style={{ color: "var(--rz-text-muted)" }}>
                    {ex.last_practice_date
                      ? `Last practice: ${ex.last_practice_date}`
                      : "No completed sessions yet"}
                  </p>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}

      {viewScope === "active" && data && (
        <>
          {/* Gentle streak strip */}
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <div className="rz-card p-4">
              <p
                className="text-xs font-semibold uppercase"
                style={{ color: "var(--rz-text-muted)" }}
              >
                Gentle Practice Rhythm
              </p>
              <p className="mt-1 text-xl font-bold" style={{ color: "var(--rz-ink)" }}>
                {data.streak.current_streak_days} day
                {data.streak.current_streak_days === 1 ? "" : "s"} streak
              </p>
              <p className="mt-0.5 text-xs" style={{ color: "var(--rz-text-muted)" }}>
                Short, regular sessions help vocabulary stick.
              </p>
            </div>
            <div className="rz-card p-4">
              <p
                className="text-xs font-semibold uppercase"
                style={{ color: "var(--rz-text-muted)" }}
              >
                Last 7 Days
              </p>
              <p className="mt-1 text-xl font-bold" style={{ color: "var(--rz-ink)" }}>
                {data.streak.active_days_last_7} active day
                {data.streak.active_days_last_7 === 1 ? "" : "s"}
              </p>
              <p className="mt-0.5 text-xs" style={{ color: "var(--rz-text-muted)" }}>
                {data.streak.last_practice_date
                  ? `Last practice: ${data.streak.last_practice_date}`
                  : "Start a skill set whenever you are ready."}
              </p>
            </div>
            <div className="rz-card p-4">
              <p
                className="text-xs font-semibold uppercase"
                style={{ color: "var(--rz-text-muted)" }}
              >
                Simulations
              </p>
              <p className="mt-1 text-xl font-bold" style={{ color: "var(--rz-ink)" }}>
                {data.simulations?.completed_count ?? 0}
              </p>
              <p className="mt-0.5 text-xs" style={{ color: "var(--rz-text-muted)" }}>
                Ungraded real-life speaking conversations
              </p>
            </div>
            <div className="rz-card p-4">
              <p
                className="text-xs font-semibold uppercase"
                style={{ color: "var(--rz-text-muted)" }}
              >
                Unreviewed Mistakes
              </p>
              <p className="mt-1 text-xl font-bold" style={{ color: "var(--rz-ink)" }}>
                {data.mistakes.total_unreviewed}
              </p>
              <p className="mt-0.5 text-xs" style={{ color: "var(--rz-text-muted)" }}>
                Items waiting to be reviewed.
              </p>
            </div>
          </div>

          {/* Per-skill timeline cards */}
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
            {activeSkills.map((skill) => {
              const list = data.skills[skill.key] ?? [];
              const latest = list.length > 0 ? list[list.length - 1] : null;
              return (
                <div
                  key={skill.key}
                  className="rz-card p-4"
                  style={{ borderTopWidth: 4, borderTopColor: skill.accentVar }}
                >
                  <div className="flex items-center justify-between gap-2">
                    <div className="flex items-center gap-1.5">
                      <h3 className="text-sm font-semibold" style={{ color: "var(--rz-ink)" }}>
                        {skill.label}
                      </h3>
                      {skill.key === "sprechen" && (
                        <Tooltip content="Estimate only; pronunciation is not assessed.">
                          <button
                            type="button"
                            aria-label="Speaking score estimate info"
                            className="inline-flex h-5 w-5 items-center justify-center rounded-full border text-[11px] font-bold"
                            style={{
                              minHeight: 20,
                              borderColor: "var(--rz-border-strong)",
                              color: "var(--rz-text-secondary)",
                            }}
                          >
                            i
                          </button>
                        </Tooltip>
                      )}
                    </div>
                    <span
                      className="rz-badge"
                      style={{
                        backgroundColor: "var(--rz-surface-muted)",
                        color: "var(--rz-text-secondary)",
                        borderColor: "var(--rz-border)",
                      }}
                    >
                      {list.length} run{list.length === 1 ? "" : "s"}
                    </span>
                  </div>
                  <p className="mt-1 text-lg font-bold" style={{ color: "var(--rz-ink)" }}>
                    {latest && typeof latest.scaled_score === "number"
                      ? `${latest.scaled_score} / 25`
                      : "— / 25"}
                  </p>
                  <ScoreMiniBars entries={list} accentVar={skill.accentVar} />
                </div>
              );
            })}
          </div>

          {/* Recent Mock Exams */}
          <div className="rz-card p-5">
            <h3
              className="text-sm font-semibold uppercase tracking-wide"
              style={{ color: "var(--rz-text-secondary)" }}
            >
              Recent Full Mock Exams
            </h3>
            {data.recent_mocks.length === 0 ? (
              <p className="mt-2 text-sm" style={{ color: "var(--rz-text-muted)" }}>
                No completed 4-module mock exams yet. Start one from Home.
              </p>
            ) : (
              <div className="mt-3 space-y-2.5">
                {data.recent_mocks.map((mk) => (
                  <div
                    key={mk.mock_id}
                    className="flex flex-wrap items-center justify-between gap-3 rounded-lg border px-4 py-3 text-sm"
                    style={{
                      backgroundColor: "var(--rz-surface-subtle)",
                      borderColor: "var(--rz-border)",
                    }}
                  >
                    <div>
                      <p className="font-semibold" style={{ color: "var(--rz-ink)" }}>
                        Total: {mk.total_score ?? "—"} / 100{" "}
                        <span
                          className="rz-badge ml-2"
                          style={
                            mk.passed
                              ? {
                                  backgroundColor: "var(--rz-success-bg)",
                                  borderColor: "var(--rz-success-border)",
                                  color: "var(--rz-success)",
                                }
                              : {
                                  backgroundColor: "var(--rz-warning-bg)",
                                  borderColor: "var(--rz-warning-border)",
                                  color: "var(--rz-warning)",
                                }
                          }
                        >
                          {mk.passed ? "Pass estimate" : "Below threshold"}
                        </span>
                      </p>
                      <p className="mt-0.5 text-xs" style={{ color: "var(--rz-text-muted)" }}>
                        {formatDateTimeInZone(
                          mk.finished_at || mk.started_at,
                          timeZone,
                        )}
                        {mk.breakdown
                          ? ` · Written ${mk.breakdown.written_total}/75 · Oral ${mk.breakdown.oral_total}/25`
                          : ""}
                      </p>
                    </div>
                    <button
                      type="button"
                      onClick={() => onOpenMock(mk.mock_id)}
                      className="rz-btn rz-btn-secondary rz-btn-sm"
                    >
                      View breakdown
                    </button>
                  </div>
                ))}
              </div>
            )}
          </div>

          {/* Mistake Bank + Retry */}
          <div className="rz-card p-5">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <h3
                  className="text-sm font-semibold uppercase tracking-wide"
                  style={{ color: "var(--rz-text-secondary)" }}
                >
                  Mistake Bank
                </h3>
                <p className="mt-0.5 text-xs" style={{ color: "var(--rz-text-muted)" }}>
                  Lesen: {data.mistakes.by_module.lesen ?? 0} · Hören:{" "}
                  {data.mistakes.by_module.hoeren ?? 0} · Schreiben:{" "}
                  {data.mistakes.by_module.schreiben ?? 0}
                </p>
              </div>
              {data.mistakes.total_unreviewed > 0 ? (
                <button
                  type="button"
                  disabled={retryLoading}
                  onClick={() => void openRetryDeck()}
                  className="rz-btn rz-btn-primary rz-btn-sm"
                >
                  {retryLoading ? "Loading..." : "Retry my mistakes"}
                </button>
              ) : (
                <p className="text-xs font-medium" style={{ color: "var(--rz-text-muted)" }}>
                  No mistakes waiting for review.
                </p>
              )}
            </div>

            {retryError && (
              <p className="mt-3 text-xs font-medium" style={{ color: "var(--rz-danger)" }}>
                {retryError}
              </p>
            )}

            {retryOpen && (
              <div
                className="mt-4 space-y-4 rounded-xl border p-4"
                style={{
                  backgroundColor: "var(--rz-surface-subtle)",
                  borderColor: "var(--rz-border)",
                }}
              >
                <div className="flex items-center justify-between gap-2">
                  <h4 className="text-sm font-semibold" style={{ color: "var(--rz-ink)" }}>
                    Retry Practice Set ({retryItems.length} items)
                  </h4>
                  <button
                    type="button"
                    onClick={() => setRetryOpen(false)}
                    className="text-xs font-semibold underline"
                    style={{ color: "var(--rz-text-muted)" }}
                  >
                    Close
                  </button>
                </div>

                {retryItems.map((item) => {
                  const graded = retryResult?.results.find(
                    (r) => r.mistake_id === item.mistake_id,
                  );
                  return (
                    <div
                      key={item.mistake_id}
                      className="space-y-2 rounded-lg border p-4 text-sm"
                      style={{
                        backgroundColor: "var(--rz-surface)",
                        borderColor: "var(--rz-border)",
                      }}
                    >
                      <p
                        className="text-xs font-semibold uppercase"
                        style={{ color: "var(--rz-text-muted)" }}
                      >
                        {item.module}
                        {item.teil ? ` · Teil ${item.teil}` : ""} — {item.item_id}
                      </p>
                      {item.context && (
                        <p
                          className="whitespace-pre-line rounded p-2.5 text-xs"
                          style={{
                            backgroundColor: "var(--rz-surface-subtle)",
                            color: "var(--rz-text-secondary)",
                          }}
                        >
                          {item.context}
                        </p>
                      )}
                      <p className="font-medium" style={{ color: "var(--rz-ink)" }}>
                        {item.prompt}
                      </p>

                      {item.kind === "choice" && item.options ? (
                        <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
                          {Object.entries(item.options).map(([optKey, label]) => {
                            const selected =
                              (retryAnswers[String(item.mistake_id)] ?? "") ===
                              optKey;
                            return (
                              <button
                                key={optKey}
                                type="button"
                                disabled={Boolean(retryResult)}
                                onClick={() =>
                                  setRetryAnswers((prev) => ({
                                    ...prev,
                                    [String(item.mistake_id)]: optKey,
                                  }))
                                }
                                className="min-h-[44px] rounded-lg border px-3 py-2 text-left text-xs transition-colors"
                                style={
                                  selected
                                    ? {
                                        backgroundColor: "var(--rz-brand)",
                                        borderColor: "var(--rz-brand)",
                                        color: "var(--rz-brand-fg)",
                                      }
                                    : {
                                        backgroundColor: "var(--rz-surface)",
                                        borderColor: "var(--rz-border-strong)",
                                        color: "var(--rz-ink)",
                                      }
                                }
                              >
                                <strong className="uppercase">{optKey})</strong>{" "}
                                {label}
                              </button>
                            );
                          })}
                        </div>
                      ) : (
                        <div
                          className="space-y-2 rounded-lg border p-3 text-xs"
                          style={{
                            backgroundColor: "var(--rz-warning-bg)",
                            borderColor: "var(--rz-warning-border)",
                            color: "var(--rz-ink)",
                          }}
                        >
                          <p>
                            <strong>Target / Sample:</strong>{" "}
                            {item.sample_or_correction}
                          </p>
                          {item.rationale && <p>{item.rationale}</p>}
                          <label className="flex items-center gap-2 font-medium">
                            <input
                              type="checkbox"
                              checked={acknowledgedIds.includes(item.mistake_id)}
                              onChange={(e) => {
                                setAcknowledgedIds((prev) =>
                                  e.target.checked
                                    ? [...prev, item.mistake_id]
                                    : prev.filter((id) => id !== item.mistake_id),
                                );
                              }}
                            />
                            Mark as reviewed
                          </label>
                        </div>
                      )}

                      {graded && (
                        <div
                          className="rounded-lg border p-2.5 text-xs"
                          style={
                            graded.correct
                              ? {
                                  backgroundColor: "var(--rz-success-bg)",
                                  borderColor: "var(--rz-success-border)",
                                  color: "var(--rz-success)",
                                }
                              : {
                                  backgroundColor: "var(--rz-danger-bg)",
                                  borderColor: "var(--rz-danger-border)",
                                  color: "var(--rz-danger)",
                                }
                          }
                        >
                          <p className="font-semibold">
                            {graded.correct
                              ? "Mastered! Cleared from your unreviewed bank."
                              : `Key: ${graded.correct_answer}`}
                          </p>
                          {graded.rationale && (
                            <p className="mt-0.5">{graded.rationale}</p>
                          )}
                        </div>
                      )}
                    </div>
                  );
                })}

                {!retryResult ? (
                  <button
                    type="button"
                    disabled={retryLoading}
                    onClick={() => void handleSubmitRetry()}
                    className="rz-btn rz-btn-primary rz-btn-sm"
                  >
                    Check my retry answers
                  </button>
                ) : (
                  <p className="text-xs font-semibold" style={{ color: "var(--rz-ink)" }}>
                    Retry checked: {retryResult.correct_count} /{" "}
                    {retryResult.graded_count} objective items answered correctly.
                  </p>
                )}
              </div>
            )}

            {data.mistakes.items.length > 0 && !retryOpen && (
              <div className="mt-3 space-y-2">
                <p className="text-xs" style={{ color: "var(--rz-text-muted)" }}>
                  Click any mistake flashcard to flip and study the correction,
                  or start the retry quiz above.
                </p>
                <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                  {data.mistakes.items.slice(0, 6).map((mk) => {
                    const flipped = flippedMistakeId === mk.id;
                    return (
                      <button
                        key={mk.id}
                        type="button"
                        aria-pressed={flipped}
                        onClick={() =>
                          setFlippedMistakeId((prev) =>
                            prev === mk.id ? null : mk.id,
                          )
                        }
                        className="rz-flip-perspective block w-full rounded-xl text-left"
                      >
                        <div
                          className={`rz-flip-inner min-h-[82px] rounded-xl ${flipped ? "is-flipped" : ""
                            }`}
                        >
                          <div
                            className="rz-flip-face rounded-xl border p-3 text-xs"
                            style={{
                              backgroundColor: "var(--rz-warning-bg)",
                              borderColor: "var(--rz-warning-border)",
                              color: "var(--rz-ink)",
                            }}
                          >
                            <div className="flex items-center justify-between gap-2">
                              <span className="font-semibold uppercase">
                                {mk.module} · {mk.item_id}
                              </span>
                              <span
                                className="text-[11px] font-medium"
                                style={{ color: "var(--rz-warning)" }}
                              >
                                Tap to flip
                              </span>
                            </div>
                            <p className="mt-1">
                              Your answer:{" "}
                              <strong style={{ color: "var(--rz-danger)" }}>
                                {mk.user_answer || "(empty)"}
                              </strong>
                            </p>
                          </div>

                          <div
                            className="rz-flip-face rz-flip-back flex flex-col justify-center rounded-xl border p-3 text-xs"
                            style={{
                              backgroundColor: "var(--rz-success-bg)",
                              borderColor: "var(--rz-success-border)",
                              color: "var(--rz-success)",
                            }}
                          >
                            <p className="font-semibold">
                              Expected: {mk.correct_answer}
                            </p>
                            {mk.rationale && (
                              <p className="mt-0.5 line-clamp-2 text-[11px]">
                                {mk.rationale}
                              </p>
                            )}
                          </div>
                        </div>
                      </button>
                    );
                  })}
                </div>
              </div>
            )}
          </div>
        </>
      )}
    </section>
  );
}
