import { useEffect, useState } from "react";
import { Consent } from "./components/Consent";
import { ExamRoom } from "./components/ExamRoom";
import { History } from "./components/History";
import { LesenPlayer } from "./components/LesenPlayer";
import { Lobby } from "./components/Lobby";
import { Login } from "./components/Login";
import { Report } from "./components/Report";
import type {
  AttemptStateResponse,
  ExamReportData,
  SessionReportRecord,
  StoredTurnItem,
} from "./lib/ws";

type Screen = "consent" | "lobby" | "exam" | "lesen" | "report" | "history";

interface HealthResponse {
  status: string;
  message: string;
  env: string;
}

interface MeResponse {
  display_name: string;
}

function getHashReportId(): string | null {
  const hash = window.location.hash;
  if (hash.startsWith("#report=")) {
    const id = hash.slice("#report=".length).trim();
    return id || null;
  }
  return null;
}

function getHashLesenId(): string | null {
  const hash = window.location.hash;
  if (hash.startsWith("#lesen=")) {
    const id = hash.slice("#lesen=".length).trim();
    return id || null;
  }
  return null;
}

function resolveInitialScreen(): Screen {
  if (getHashReportId()) {
    return "report";
  }
  if (getHashLesenId()) {
    return "lesen";
  }
  if (window.location.hash === "#history") {
    return "history";
  }
  return window.sessionStorage.getItem("sprechpath_consent") === "accepted"
    ? "lobby"
    : "consent";
}

export function App() {
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [healthError, setHealthError] = useState<string | null>(null);
  const [user, setUser] = useState<string | null>(null);
  const [authChecked, setAuthChecked] = useState(false);
  const [screen, setScreen] = useState<Screen>(resolveInitialScreen);
  const [activeReport, setActiveReport] = useState<{
    report: ExamReportData;
    turns?: StoredTurnItem[];
    startedAt?: string;
  } | null>(null);
  const [reportLoadError, setReportLoadError] = useState<string | null>(null);
  const [activeLesenAttempt, setActiveLesenAttempt] =
    useState<AttemptStateResponse | null>(null);
  const [lesenLoadError, setLesenLoadError] = useState<string | null>(null);

  useEffect(() => {
    const controller = new AbortController();

    async function loadInitialState() {
      try {
        const [healthRes, meRes] = await Promise.all([
          fetch("/api/health", { signal: controller.signal }),
          fetch("/api/me", {
            signal: controller.signal,
            credentials: "include",
          }),
        ]);

        if (healthRes.ok) {
          const data = (await healthRes.json()) as HealthResponse;
          setHealth(data);
        } else {
          setHealthError(`HTTP ${healthRes.status}`);
        }

        if (meRes.ok) {
          const me = (await meRes.json()) as MeResponse;
          setUser(me.display_name);

          const hashLesenId = getHashLesenId();
          if (hashLesenId) {
            const lesenRes = await fetch(`/api/attempts/${hashLesenId}`, {
              signal: controller.signal,
              credentials: "include",
            });
            if (lesenRes.ok) {
              const attempt = (await lesenRes.json()) as AttemptStateResponse;
              setActiveLesenAttempt(attempt);
              setLesenLoadError(null);
              setScreen("lesen");
            } else {
              setLesenLoadError("Could not find that saved Lesen session.");
            }
          } else {
            const hashReportId = getHashReportId();
            if (hashReportId) {
              const repRes = await fetch(
                `/api/sessions/${hashReportId}/report`,
                {
                  signal: controller.signal,
                  credentials: "include",
                },
              );
              if (repRes.ok) {
                const record = (await repRes.json()) as SessionReportRecord;
                if (record.report) {
                  setActiveReport({
                    report: record.report,
                    turns: record.turns,
                    startedAt: record.session.started_at,
                  });
                } else {
                  setReportLoadError("No report was saved for that session.");
                }
              } else {
                setReportLoadError("Could not find that saved report.");
              }
            }
          }
        }
      } catch (err) {
        if ((err as Error).name !== "AbortError") {
          setHealthError(
            err instanceof Error ? err.message : "Failed to reach backend",
          );
        }
      } finally {
        setAuthChecked(true);
      }
    }

    void loadInitialState();
    return () => controller.abort();
  }, []);

  async function handleLogout() {
    await fetch("/api/logout", {
      method: "POST",
      credentials: "include",
    });
    window.location.hash = "";
    setUser(null);
    setActiveReport(null);
    setReportLoadError(null);
    setActiveLesenAttempt(null);
    setLesenLoadError(null);
    setScreen(
      window.sessionStorage.getItem("sprechpath_consent") === "accepted"
        ? "lobby"
        : "consent",
    );
  }

  function handleConsentAccepted() {
    window.sessionStorage.setItem("sprechpath_consent", "accepted");
    window.location.hash = "";
    setScreen("lobby");
  }

  function openLobby() {
    window.location.hash = "";
    setReportLoadError(null);
    setActiveLesenAttempt(null);
    setLesenLoadError(null);
    setScreen("lobby");
  }

  async function handleStartLesen(
    setId: string | null,
    mode: "practice" | "exam",
  ) {
    const res = await fetch("/api/attempts", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      credentials: "include",
      body: JSON.stringify({
        module: "lesen",
        set_id: setId,
        mode,
      }),
    });
    if (!res.ok) {
      let detail = "Could not start Lesen session.";
      try {
        const body = (await res.json()) as { detail?: string };
        if (body.detail) {
          detail = body.detail;
        }
      } catch {
        // Ignore parse error on non-JSON response.
      }
      throw new Error(detail);
    }
    const attempt = (await res.json()) as AttemptStateResponse;
    setActiveLesenAttempt(attempt);
    setLesenLoadError(null);
    window.location.hash = `lesen=${attempt.attempt_id}`;
    setScreen("lesen");
  }

  function openHistory() {
    window.location.hash = "#history";
    setReportLoadError(null);
    setScreen("history");
  }

  function handleExamReportReady(
    report: ExamReportData,
    sessionId: string | null,
  ) {
    setReportLoadError(null);
    setActiveReport({ report });
    if (sessionId) {
      window.location.hash = `#report=${sessionId}`;
    }
    setScreen("report");
  }

  function handleOpenStoredReport(record: SessionReportRecord) {
    if (!record.report) {
      return;
    }
    setReportLoadError(null);
    setActiveReport({
      report: record.report,
      turns: record.turns,
      startedAt: record.session.started_at,
    });
    window.location.hash = `#report=${record.session.id}`;
    setScreen("report");
  }

  return (
    <main className="mx-auto flex min-h-screen max-w-5xl flex-col justify-center px-4 py-8 sm:px-6">
      <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm sm:p-8">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div>
            <p className="text-xs font-semibold uppercase tracking-wider text-slate-500">
              SprechPath
            </p>
            <h1 className="mt-1 text-2xl font-semibold text-slate-900">
              Goethe-Zertifikat A2 Speaking Practice
            </h1>
            <p className="mt-1 text-xs text-slate-600">
              Practice estimate only, not an official result. Adults (18+) only.
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-3">
            <div
              className="rounded-lg border border-slate-200 bg-slate-50 px-3 py-1.5 text-xs"
              role="status"
              aria-live="polite"
            >
              {!authChecked && <span className="text-slate-600">Checking...</span>}
              {authChecked && health && (
                <span className="font-semibold text-emerald-700">
                  {health.message} ({health.env})
                </span>
              )}
              {authChecked && healthError && (
                <span className="font-semibold text-rose-700">
                  Backend unavailable ({healthError})
                </span>
              )}
            </div>

            {authChecked && user && screen !== "exam" && (
              <button
                type="button"
                onClick={openHistory}
                className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-medium text-slate-800 hover:bg-slate-100 focus:outline-none focus:ring-2 focus:ring-slate-400"
              >
                History
              </button>
            )}

            {authChecked && user && (
              <button
                type="button"
                onClick={() => void handleLogout()}
                className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-medium text-slate-800 hover:bg-slate-100 focus:outline-none focus:ring-2 focus:ring-slate-400"
              >
                Sign out ({user})
              </button>
            )}
          </div>
        </div>

        {authChecked && !user && (
          <Login onSuccess={(displayName) => setUser(displayName)} />
        )}

        {authChecked && user && screen === "consent" && (
          <Consent displayName={user} onAccept={handleConsentAccepted} />
        )}

        {authChecked && user && screen === "lobby" && (
          <Lobby
            displayName={user}
            onStartExam={() => {
              window.location.hash = "";
              setScreen("exam");
            }}
            onStartLesen={handleStartLesen}
            onOpenHistory={openHistory}
          />
        )}

        {authChecked && user && screen === "lesen" && activeLesenAttempt && (
          <LesenPlayer
            key={activeLesenAttempt.attempt_id}
            initialAttempt={activeLesenAttempt}
            onExitLobby={openLobby}
          />
        )}

        {authChecked && user && screen === "lesen" && !activeLesenAttempt && (
          <div className="mt-6 space-y-3 rounded-xl border border-slate-200 bg-slate-50 p-5 text-sm text-slate-700">
            <p>{lesenLoadError ?? "Loading saved Lesen session..."}</p>
            <button
              type="button"
              onClick={openLobby}
              className="rounded-lg bg-slate-900 px-4 py-2 text-xs font-semibold text-white hover:bg-slate-800"
            >
              Back to lobby
            </button>
          </div>
        )}

        {authChecked && user && screen === "exam" && (
          <ExamRoom
            onExitLobby={openLobby}
            onReportReady={handleExamReportReady}
          />
        )}

        {authChecked && user && screen === "history" && (
          <History
            onBackToLobby={openLobby}
            onOpenReport={handleOpenStoredReport}
          />
        )}

        {authChecked && user && screen === "report" && activeReport && (
          <Report
            report={activeReport.report}
            turns={activeReport.turns}
            startedAt={activeReport.startedAt}
            onBackToLobby={openLobby}
            onOpenHistory={openHistory}
          />
        )}

        {authChecked && user && screen === "report" && !activeReport && (
          <div className="mt-6 space-y-3 rounded-xl border border-slate-200 bg-slate-50 p-5 text-sm text-slate-700">
            <p>{reportLoadError ?? "Loading saved feedback report..."}</p>
            <button
              type="button"
              onClick={openLobby}
              className="rounded-lg bg-slate-900 px-4 py-2 text-xs font-semibold text-white hover:bg-slate-800"
            >
              Back to lobby
            </button>
          </div>
        )}
      </section>
    </main>
  );
}

export default App;
