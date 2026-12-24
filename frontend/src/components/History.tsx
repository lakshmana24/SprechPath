import { useEffect, useState } from "react";
import type { SessionReportRecord, SessionSummaryItem } from "../lib/ws";

interface HistoryProps {
  profileId: string;
  onBackToLobby: () => void;
  onOpenReport: (record: SessionReportRecord) => void;
}

export function History({ profileId, onBackToLobby, onOpenReport }: HistoryProps) {
  const [sessions, setSessions] = useState<SessionSummaryItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [loadingId, setLoadingId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const controller = new AbortController();

    async function fetchSessions() {
      try {
        const res = await fetch(
          `/api/sessions?profile=${encodeURIComponent(profileId)}`,
          {
            signal: controller.signal,
            credentials: "include",
          },
        );
        if (!res.ok) {
          throw new Error(`HTTP ${res.status}`);
        }
        const data = (await res.json()) as { sessions: SessionSummaryItem[] };
        setSessions(data.sessions);
      } catch (err) {
        if ((err as Error).name !== "AbortError") {
          setError("Could not load your past exam sessions.");
        }
      } finally {
        setLoading(false);
      }
    }

    void fetchSessions();
    return () => controller.abort();
  }, [profileId]);

  async function handleViewReport(sessionId: string) {
    setError(null);
    setLoadingId(sessionId);
    try {
      const res = await fetch(`/api/sessions/${sessionId}/report`, {
        credentials: "include",
      });
      if (!res.ok) {
        throw new Error(`HTTP ${res.status}`);
      }
      const record = (await res.json()) as SessionReportRecord;
      if (!record.report) {
        setError("No report was saved for this session.");
        return;
      }
      onOpenReport(record);
    } catch {
      setError("Could not load that session report.");
    } finally {
      setLoadingId(null);
    }
  }

  return (
    <section
      aria-labelledby="history-heading"
      className="mt-6 space-y-4 rounded-xl border border-slate-200 bg-slate-50 p-6"
    >
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 id="history-heading" className="text-lg font-semibold text-slate-900">
            Past Speaking Reports
          </h2>
          <p className="text-xs text-slate-600">
            Sprechen transcripts and practice estimates saved on this server (no
            audio stored). Written module scores &amp; mistakes live in{" "}
            <strong>Progress</strong>.
          </p>
        </div>
        <button
          type="button"
          onClick={onBackToLobby}
          className="rounded-lg bg-slate-900 px-4 py-2 text-xs font-semibold text-white hover:bg-slate-800 focus:outline-none focus:ring-2 focus:ring-slate-500"
        >
          Back to lobby
        </button>
      </div>

      {error && (
        <div
          role="alert"
          className="rounded-lg border border-rose-300 bg-rose-50 px-3 py-2 text-sm text-rose-800"
        >
          {error}
        </div>
      )}

      {loading && (
        <p className="text-sm text-slate-600">Loading past sessions...</p>
      )}

      {!loading && sessions.length === 0 && (
        <p className="rounded-lg border border-slate-200 bg-white p-4 text-sm text-slate-600">
          No mock exams recorded under your name yet.
        </p>
      )}

      {!loading && sessions.length > 0 && (
        <ul className="space-y-2.5">
          {sessions.map((item) => (
            <li
              key={item.id}
              className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-slate-200 bg-white px-4 py-3"
            >
              <div>
                <p className="text-sm font-medium text-slate-900">
                  {new Date(item.started_at).toLocaleString()}
                </p>
                <p className="mt-0.5 text-xs text-slate-600">
                  Status:{" "}
                  <span className="font-semibold capitalize">
                    {item.status.replace("_", " ")}
                  </span>
                </p>
              </div>

              {item.has_report ? (
                <button
                  type="button"
                  disabled={loadingId === item.id}
                  onClick={() => void handleViewReport(item.id)}
                  className="rounded-lg border border-slate-300 bg-white px-3.5 py-1.5 text-xs font-semibold text-slate-800 hover:bg-slate-100 focus:outline-none focus:ring-2 focus:ring-slate-400 disabled:opacity-50"
                >
                  {loadingId === item.id ? "Loading..." : "View report"}
                </button>
              ) : (
                <span className="text-xs text-slate-500">No report</span>
              )}
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
