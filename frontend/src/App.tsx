import { useEffect, useState } from "react";
import { Consent } from "./components/Consent";
import { Dashboard } from "./components/Dashboard";
import { ExamRoom } from "./components/ExamRoom";
import { History } from "./components/History";
import { HoerenPlayer } from "./components/HoerenPlayer";
import { LesenPlayer } from "./components/LesenPlayer";
import { Lobby } from "./components/Lobby";
import { Login } from "./components/Login";
import { MockExamRunner } from "./components/MockExamRunner";
import { ProfileSelector } from "./components/ProfileSelector";
import { Report } from "./components/Report";
import { SchreibenPlayer } from "./components/SchreibenPlayer";
import { BrandWordmark, ThemeToggle, TooltipProvider } from "./components/ui";
import type {
  AttemptStateResponse,
  CatalogResponse,
  ExamReportData,
  MockExamState,
  SessionReportRecord,
  StoredTurnItem,
} from "./lib/ws";

type Screen =
  | "consent"
  | "profile"
  | "lobby"
  | "exam"
  | "lesen"
  | "hoeren"
  | "schreiben"
  | "mock"
  | "dashboard"
  | "report"
  | "history";

interface HealthResponse {
  status: string;
  message: string;
  env: string;
}

interface MeResponse {
  display_name: string;
}

const PROFILE_STORAGE_KEY = "rumzhi_profile_id";

function getHashReportId(): string | null {
  const hash = window.location.hash;
  if (hash.startsWith("#report=")) {
    const id = hash.slice("#report=".length).trim();
    return id || null;
  }
  return null;
}

function getHashMockId(): string | null {
  const hash = window.location.hash;
  if (hash.startsWith("#mock=")) {
    const id = hash.slice("#mock=".length).trim();
    return id || null;
  }
  return null;
}

function getHashAttemptTarget(): {
  screen: "lesen" | "hoeren" | "schreiben";
  attemptId: string;
} | null {
  const hash = window.location.hash;
  if (hash.startsWith("#lesen=")) {
    const id = hash.slice("#lesen=".length).trim();
    return id ? { screen: "lesen", attemptId: id } : null;
  }
  if (hash.startsWith("#hoeren=")) {
    const id = hash.slice("#hoeren=".length).trim();
    return id ? { screen: "hoeren", attemptId: id } : null;
  }
  if (hash.startsWith("#schreiben=")) {
    const id = hash.slice("#schreiben=".length).trim();
    return id ? { screen: "schreiben", attemptId: id } : null;
  }
  return null;
}

function resolveInitialScreen(): Screen {
  if (getHashMockId()) {
    return "mock";
  }
  if (getHashReportId()) {
    return "report";
  }
  const hashAttempt = getHashAttemptTarget();
  if (hashAttempt) {
    return hashAttempt.screen;
  }
  if (window.location.hash === "#dashboard") {
    return "dashboard";
  }
  if (window.location.hash === "#history") {
    return "history";
  }
  if (window.sessionStorage.getItem("rumzhi_consent") !== "accepted") {
    return "consent";
  }
  return window.localStorage.getItem(PROFILE_STORAGE_KEY) ? "lobby" : "profile";
}

export function App() {
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [healthError, setHealthError] = useState<string | null>(null);
  const [user, setUser] = useState<string | null>(null);
  const [authChecked, setAuthChecked] = useState(false);
  const [catalogData, setCatalogData] = useState<CatalogResponse | null>(null);
  const [selectedProfileId, setSelectedProfileId] = useState<string>(() => {
    return window.localStorage.getItem(PROFILE_STORAGE_KEY) || "";
  });
  const [screen, setScreen] = useState<Screen>(resolveInitialScreen);
  const [activeReport, setActiveReport] = useState<{
    report: ExamReportData;
    turns?: StoredTurnItem[];
    startedAt?: string;
  } | null>(null);
  const [reportLoadError, setReportLoadError] = useState<string | null>(null);
  const [activeAttempt, setActiveAttempt] =
    useState<AttemptStateResponse | null>(null);
  const [attemptLoadError, setAttemptLoadError] = useState<string | null>(null);
  const [activeMock, setActiveMock] = useState<MockExamState | null>(null);
  const [mockLoadError, setMockLoadError] = useState<string | null>(null);

  async function loadCatalog(signal?: AbortSignal): Promise<CatalogResponse | null> {
    const res = await fetch("/api/catalog", {
      signal,
      credentials: "include",
    });
    if (!res.ok) {
      return null;
    }
    const data = (await res.json()) as CatalogResponse;
    setCatalogData(data);
    const stored = window.localStorage.getItem(PROFILE_STORAGE_KEY);
    if (stored && data.profiles[stored]) {
      setSelectedProfileId(stored);
    } else if (data.profiles[data.default_profile_id]) {
      setSelectedProfileId(data.default_profile_id);
    }
    return data;
  }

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
          const loadedCatalog = await loadCatalog(controller.signal);

          const hashMockId = getHashMockId();
          const hashAttempt = getHashAttemptTarget();
          if (hashMockId) {
            const mockRes = await fetch(`/api/mock/${hashMockId}`, {
              signal: controller.signal,
              credentials: "include",
            });
            if (mockRes.ok) {
              const mockData = (await mockRes.json()) as MockExamState;
              setActiveMock(mockData);
              setMockLoadError(null);
              setScreen("mock");
            } else {
              setMockLoadError("Could not find that saved mock exam.");
            }
          } else if (hashAttempt) {
            const attRes = await fetch(
              `/api/attempts/${hashAttempt.attemptId}`,
              {
                signal: controller.signal,
                credentials: "include",
              },
            );
            if (attRes.ok) {
              const attempt = (await attRes.json()) as AttemptStateResponse;
              setActiveAttempt(attempt);
              setAttemptLoadError(null);
              setScreen(attempt.module);
            } else {
              setAttemptLoadError("Could not find that saved session.");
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
            } else if (
              window.sessionStorage.getItem("rumzhi_consent") === "accepted" &&
              loadedCatalog
            ) {
              const stored = window.localStorage.getItem(PROFILE_STORAGE_KEY);
              if (!stored || !loadedCatalog.profiles[stored]) {
                setScreen("profile");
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

  const activeProfileId =
    selectedProfileId || catalogData?.default_profile_id || "de-goethe-a2";
  const activeProfile = catalogData?.profiles[activeProfileId] ?? null;

  async function handleLoginSuccess(displayName: string) {
    setUser(displayName);
    const loadedCatalog = await loadCatalog();
    if (window.sessionStorage.getItem("rumzhi_consent") !== "accepted") {
      setScreen("consent");
      return;
    }
    const stored = window.localStorage.getItem(PROFILE_STORAGE_KEY);
    if (stored && loadedCatalog?.profiles[stored]) {
      setSelectedProfileId(stored);
      setScreen("lobby");
    } else {
      setScreen("profile");
    }
  }

  async function handleLogout() {
    await fetch("/api/logout", {
      method: "POST",
      credentials: "include",
    });
    window.location.hash = "";
    setUser(null);
    setActiveReport(null);
    setReportLoadError(null);
    setActiveAttempt(null);
    setAttemptLoadError(null);
    setActiveMock(null);
    setMockLoadError(null);
    setScreen(
      window.sessionStorage.getItem("rumzhi_consent") === "accepted"
        ? window.localStorage.getItem(PROFILE_STORAGE_KEY)
          ? "lobby"
          : "profile"
        : "consent",
    );
  }

  function handleConsentAccepted() {
    window.sessionStorage.setItem("rumzhi_consent", "accepted");
    window.location.hash = "";
    const stored = window.localStorage.getItem(PROFILE_STORAGE_KEY);
    if (stored && catalogData?.profiles[stored]) {
      setSelectedProfileId(stored);
      setScreen("lobby");
    } else {
      setScreen("profile");
    }
  }

  function handleProfileSelected(profileId: string) {
    window.localStorage.setItem(PROFILE_STORAGE_KEY, profileId);
    setSelectedProfileId(profileId);
    window.location.hash = "";
    setScreen("lobby");
  }

  function openLobby() {
    window.location.hash = "";
    setReportLoadError(null);
    setActiveAttempt(null);
    setAttemptLoadError(null);
    setActiveMock(null);
    setMockLoadError(null);
    setScreen("lobby");
  }

  function openProfileSelector() {
    window.location.hash = "";
    setReportLoadError(null);
    setActiveAttempt(null);
    setAttemptLoadError(null);
    setActiveMock(null);
    setMockLoadError(null);
    setScreen("profile");
  }

  async function handleStartMock() {
    const res = await fetch("/api/mock", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      credentials: "include",
      body: JSON.stringify({ profile: activeProfileId }),
    });
    if (!res.ok) {
      let detail = "Could not start full mock exam.";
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
    const mockData = (await res.json()) as MockExamState;
    setActiveMock(mockData);
    setMockLoadError(null);
    window.location.hash = `mock=${mockData.mock_id}`;
    setScreen("mock");
  }

  async function handleOpenMockById(mockId: string) {
    setMockLoadError(null);
    const res = await fetch(`/api/mock/${mockId}`, { credentials: "include" });
    if (res.ok) {
      const mockData = (await res.json()) as MockExamState;
      setActiveMock(mockData);
      window.location.hash = `mock=${mockId}`;
      setScreen("mock");
    } else {
      setMockLoadError("Could not load that mock exam.");
      setActiveMock(null);
      setScreen("mock");
    }
  }

  function openDashboard() {
    window.location.hash = "#dashboard";
    setReportLoadError(null);
    setMockLoadError(null);
    setScreen("dashboard");
  }

  async function handleStartAttempt(
    module: "lesen" | "hoeren" | "schreiben",
    setId: string | null,
    mode: "practice" | "exam",
  ) {
    const res = await fetch("/api/attempts", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      credentials: "include",
      body: JSON.stringify({
        module,
        set_id: setId,
        mode,
        profile: activeProfileId,
      }),
    });
    if (!res.ok) {
      let detail = `Could not start ${module} session.`;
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
    setActiveAttempt(attempt);
    setAttemptLoadError(null);
    window.location.hash = `${module}=${attempt.attempt_id}`;
    setScreen(module);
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

  const headerTitle = activeProfile
    ? activeProfile.suite_title
    : "Goethe-Zertifikat A2 Practice Suite";

  return (
    <TooltipProvider>
    <main className="mx-auto flex min-h-screen w-full max-w-5xl flex-col justify-center px-3 py-6 sm:px-6 sm:py-8">
      <section className="rz-enter rz-card p-4 sm:p-8">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div>
            <div className="flex flex-wrap items-center gap-3">
              <BrandWordmark sizePx={18} />
              <span
                className="text-xs font-medium"
                style={{ color: "var(--rz-text-muted)" }}
              >
                For exams and everyday
              </span>
            </div>
            <h1 className="mt-2 text-2xl font-bold tracking-tight text-slate-900">
              {headerTitle}
            </h1>
            <p className="mt-1 text-xs font-medium text-slate-700">
              Full Mock Exam · Individual Tests (Lesen · Hören · Schreiben ·
              Sprechen) · Score Reports · Mistake Bank &amp; Learning
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2.5">
            <ThemeToggle compact />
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

            {authChecked &&
              user &&
              activeProfile &&
              screen !== "exam" &&
              screen !== "mock" &&
              screen !== "consent" && (
                <button
                  type="button"
                  onClick={openProfileSelector}
                  aria-label={`${activeProfile.short_label} (switch exam profile)`}
                  title="Switch exam profile"
                  className="rounded-lg border border-slate-300 bg-slate-50 px-3 py-1.5 text-xs font-medium text-slate-800 hover:bg-slate-100 focus:outline-none focus:ring-2 focus:ring-slate-400"
                >
                  {activeProfile.short_label}
                </button>
              )}

            {authChecked &&
              user &&
              screen !== "exam" &&
              screen !== "mock" &&
              screen !== "consent" &&
              screen !== "profile" && (
                <>
                  <button
                    type="button"
                    onClick={openDashboard}
                    className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-medium text-slate-800 hover:bg-slate-100 focus:outline-none focus:ring-2 focus:ring-slate-400"
                  >
                    Progress
                  </button>
                  <button
                    type="button"
                    onClick={openHistory}
                    className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-medium text-slate-800 hover:bg-slate-100 focus:outline-none focus:ring-2 focus:ring-slate-400"
                  >
                    History
                  </button>
                </>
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

        <div
          key={!authChecked ? "loading" : !user ? "login" : screen}
          className="rz-enter"
        >
          {authChecked && !user && (
            <Login onSuccess={(displayName) => void handleLoginSuccess(displayName)} />
          )}

          {authChecked && user && screen === "consent" && (
            <Consent displayName={user} onAccept={handleConsentAccepted} />
          )}

          {authChecked && user && screen === "profile" && catalogData && (
            <ProfileSelector
              catalog={catalogData.catalog}
              profiles={catalogData.profiles}
              initialProfileId={activeProfileId}
              onConfirm={handleProfileSelected}
            />
          )}

          {authChecked && user && screen === "profile" && !catalogData && (
            <div className="mt-6 rounded-xl border border-slate-200 bg-slate-50 p-5 text-sm text-slate-700">
              Loading exam catalog...
            </div>
          )}

          {authChecked && user && screen === "lobby" && (
            <Lobby
              displayName={user}
              profileId={activeProfileId}
              onStartExam={() => {
                window.location.hash = "";
                setScreen("exam");
              }}
              onStartAttempt={handleStartAttempt}
              onStartMock={handleStartMock}
              onOpenDashboard={openDashboard}
              onOpenHistory={openHistory}
            />
          )}

          {authChecked && user && screen === "mock" && activeMock && (
            <MockExamRunner
              key={activeMock.mock_id}
              initialMock={activeMock}
              profileId={activeProfileId}
              speechRecognitionLang={activeProfile?.locale.speech_recognition_lang}
              ttsVoiceLang={activeProfile?.locale.tts_voice_lang}
              onExitLobby={openLobby}
              onOpenDashboard={openDashboard}
            />
          )}

          {authChecked && user && screen === "mock" && !activeMock && (
            <div className="mt-6 space-y-3 rounded-xl border border-slate-200 bg-slate-50 p-5 text-sm text-slate-700">
              <p>{mockLoadError ?? "Loading saved mock exam..."}</p>
              <button
                type="button"
                onClick={openLobby}
                className="rounded-lg bg-slate-900 px-4 py-2 text-xs font-semibold text-white hover:bg-slate-800"
              >
                Back to lobby
              </button>
            </div>
          )}

          {authChecked && user && screen === "dashboard" && (
            <Dashboard
              profileId={activeProfileId}
              onBackToLobby={openLobby}
              onOpenMock={(id) => void handleOpenMockById(id)}
            />
          )}

          {authChecked && user && screen === "lesen" && activeAttempt && (
            <LesenPlayer
              key={activeAttempt.attempt_id}
              initialAttempt={activeAttempt}
              onExitLobby={openLobby}
            />
          )}

          {authChecked && user && screen === "hoeren" && activeAttempt && (
            <HoerenPlayer
              key={activeAttempt.attempt_id}
              initialAttempt={activeAttempt}
              onExitLobby={openLobby}
            />
          )}

          {authChecked && user && screen === "schreiben" && activeAttempt && (
            <SchreibenPlayer
              key={activeAttempt.attempt_id}
              initialAttempt={activeAttempt}
              onExitLobby={openLobby}
            />
          )}

          {authChecked &&
            user &&
            (screen === "lesen" ||
              screen === "hoeren" ||
              screen === "schreiben") &&
            !activeAttempt && (
              <div className="mt-6 space-y-3 rounded-xl border border-slate-200 bg-slate-50 p-5 text-sm text-slate-700">
                <p>{attemptLoadError ?? "Loading saved session..."}</p>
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
              profileId={activeProfileId}
              speechRecognitionLang={activeProfile?.locale.speech_recognition_lang}
              ttsVoiceLang={activeProfile?.locale.tts_voice_lang}
              onExitLobby={openLobby}
              onReportReady={handleExamReportReady}
            />
          )}

          {authChecked && user && screen === "history" && (
            <History
              profileId={activeProfileId}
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
        </div>
        <footer
          className="mt-6 border-t pt-4 text-xs"
          style={{
            borderColor: "var(--rz-border)",
            color: "var(--rz-text-muted)",
          }}
        >
          Practice estimate only, not an official result. Not affiliated with
          Goethe-Institut or telc.
        </footer>
      </section>
    </main>
    </TooltipProvider>
  );
}

export default App;
