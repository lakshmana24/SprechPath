import { Suspense, lazy, useCallback, useEffect, useState } from "react";
import { AppShell, type SwitcherExamOption } from "./components/AppShell";
const PreferencesPage = lazy(() =>
  import("./components/AccountAndLegalPages").then((m) => ({
    default: m.PreferencesPage,
  })),
);
const ProfilePage = lazy(() =>
  import("./components/AccountAndLegalPages").then((m) => ({
    default: m.ProfilePage,
  })),
);
const PrivacyPage = lazy(() =>
  import("./components/AccountAndLegalPages").then((m) => ({
    default: m.PrivacyPage,
  })),
);
const LicencesPage = lazy(() =>
  import("./components/AccountAndLegalPages").then((m) => ({
    default: m.LicencesPage,
  })),
);
import { Consent } from "./components/Consent";
import { Lobby } from "./components/Lobby";
import { Login, type AuthUserSummary } from "./components/Login";
import { TermsPage } from "./components/TermsPage";
import { BrandWordmark, LoadingSplash, TooltipProvider } from "./components/ui";
import { prefersReducedMotion } from "./lib/motion";
import { UI_STRINGS } from "./lib/strings";

const AboutPage = lazy(() =>
  import("./components/AboutPage").then((m) => ({ default: m.AboutPage })),
);
const CommunityPage = lazy(() =>
  import("./components/CommunityPage").then((m) => ({ default: m.CommunityPage })),
);
const Dashboard = lazy(() =>
  import("./components/Dashboard").then((m) => ({ default: m.Dashboard })),
);
const ExamRoom = lazy(() =>
  import("./components/ExamRoom").then((m) => ({ default: m.ExamRoom })),
);
const History = lazy(() =>
  import("./components/History").then((m) => ({ default: m.History })),
);
const HoerenPlayer = lazy(() =>
  import("./components/HoerenPlayer").then((m) => ({ default: m.HoerenPlayer })),
);
const LesenPlayer = lazy(() =>
  import("./components/LesenPlayer").then((m) => ({ default: m.LesenPlayer })),
);
const MockExamRunner = lazy(() =>
  import("./components/MockExamRunner").then((m) => ({ default: m.MockExamRunner })),
);
const MockExamsPage = lazy(() =>
  import("./components/MockExamsPage").then((m) => ({ default: m.MockExamsPage })),
);
const ProfileSelector = lazy(() =>
  import("./components/ProfileSelector").then((m) => ({ default: m.ProfileSelector })),
);
const Report = lazy(() =>
  import("./components/Report").then((m) => ({ default: m.Report })),
);
const SchreibenPlayer = lazy(() =>
  import("./components/SchreibenPlayer").then((m) => ({ default: m.SchreibenPlayer })),
);
const SimulationsPage = lazy(() =>
  import("./components/SimulationsPage").then((m) => ({ default: m.SimulationsPage })),
);
const SimulationRoom = lazy(() =>
  import("./components/SimulationRoom").then((m) => ({ default: m.SimulationRoom })),
);
const SimulationReportView = lazy(() =>
  import("./components/SimulationRoom").then((m) => ({
    default: m.SimulationReportView,
  })),
);
import {
  hashToPath,
  navigateTo,
  parseRoute,
  type AppRoute,
} from "./lib/router";
import {
  isSimulationReport,
  type AttemptStateResponse,
  type CatalogResponse,
  type ExamReportData,
  type MockExamState,
  type SessionReportRecord,
  type SimulationReportData,
  type StoredTurnItem,
} from "./lib/ws";

interface HealthResponse {
  status: string;
  message: string;
  env: string;
}

const PROFILE_STORAGE_KEY = "rumzhi_profile_id";
const SPLASH_MIN_MS = 950;
const SPLASH_EXIT_MS = 220;

function isSplashDisabled(): boolean {
  if (prefersReducedMotion()) {
    return true;
  }
  if (import.meta.env.VITE_DISABLE_SPLASH === "1") {
    return true;
  }
  if (typeof window === "undefined") {
    return true;
  }
  if (window.localStorage.getItem("rumzhi_no_splash") === "1") {
    return true;
  }
  return new URLSearchParams(window.location.search).get("noSplash") === "1";
}

function getInitialRoute(): AppRoute {
  const legacyPath = hashToPath(window.location.hash);
  if (legacyPath) {
    window.history.replaceState({}, "", legacyPath);
    return parseRoute(legacyPath);
  }
  return parseRoute(window.location.pathname);
}

export function App() {
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [healthError, setHealthError] = useState<string | null>(null);
  const [user, setUser] = useState<string | null>(null);
  const [authUser, setAuthUser] = useState<AuthUserSummary | null>(null);
  const [authChecked, setAuthChecked] = useState(false);
  const [splashMinDone, setSplashMinDone] = useState<boolean>(() =>
    isSplashDisabled(),
  );
  const [splashMounted, setSplashMounted] = useState<boolean>(
    () => !isSplashDisabled(),
  );
  const [consentAccepted, setConsentAccepted] = useState<boolean>(
    () => window.sessionStorage.getItem("rumzhi_consent") === "accepted",
  );
  const [catalogData, setCatalogData] = useState<CatalogResponse | null>(null);
  const [enrolledIds, setEnrolledIds] = useState<string[]>([]);
  const [selectedProfileId, setSelectedProfileId] = useState<string>(
    () => window.localStorage.getItem(PROFILE_STORAGE_KEY) || "",
  );
  const [route, setRoute] = useState<AppRoute>(getInitialRoute);
  const [activeReport, setActiveReport] = useState<{
    id?: string;
    report: ExamReportData | SimulationReportData;
    turns?: StoredTurnItem[];
    startedAt?: string;
  } | null>(null);
  const [reportLoadError, setReportLoadError] = useState<string | null>(null);
  const [activeAttempt, setActiveAttempt] =
    useState<AttemptStateResponse | null>(null);
  const [attemptLoadError, setAttemptLoadError] = useState<string | null>(null);
  const [activeMock, setActiveMock] = useState<MockExamState | null>(null);
  const [mockLoadError, setMockLoadError] = useState<string | null>(null);

  const loadCatalog = useCallback(async (signal?: AbortSignal) => {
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
  }, []);

  const loadUserExams = useCallback(async (signal?: AbortSignal) => {
    try {
      const res = await fetch("/api/user/exams", {
        signal,
        credentials: "include",
      });
      if (!res.ok) {
        return null;
      }
      const data = (await res.json()) as {
        active_profile_id: string;
        exams: { profile_id: string; is_active: boolean }[];
      };
      setEnrolledIds((data.exams ?? []).map((e) => e.profile_id));
      return data;
    } catch {
      return null;
    }
  }, []);

  const syncRoute = useCallback((path: string, replace = false) => {
    navigateTo(path, replace);
  }, []);

  useEffect(() => {
    function handleLocationChange() {
      const legacy = hashToPath(window.location.hash);
      if (legacy) {
        window.history.replaceState({}, "", legacy);
        setRoute(parseRoute(legacy));
        return;
      }
      setRoute(parseRoute(window.location.pathname));
    }
    window.addEventListener("popstate", handleLocationChange);
    window.addEventListener("hashchange", handleLocationChange);
    return () => {
      window.removeEventListener("popstate", handleLocationChange);
      window.removeEventListener("hashchange", handleLocationChange);
    };
  }, []);

  // Load initial health, auth, and catalog.
  useEffect(() => {
    const controller = new AbortController();

    async function boot() {
      try {
        const [healthRes, meRes] = await Promise.all([
          fetch("/api/health", { signal: controller.signal }),
          fetch("/api/me", {
            signal: controller.signal,
            credentials: "include",
          }),
        ]);

        if (healthRes.ok) {
          setHealth((await healthRes.json()) as HealthResponse);
        } else {
          setHealthError(`HTTP ${healthRes.status}`);
        }

        const loaded = await loadCatalog(controller.signal);

        if (meRes.ok) {
          const me = (await meRes.json()) as AuthUserSummary;
          setUser(me.display_name);
          setAuthUser(me);
          void loadUserExams(controller.signal);
          if (me.id && !me.needs_terms_acceptance) {
            setConsentAccepted(true);
            window.sessionStorage.setItem("rumzhi_consent", "accepted");
          } else if (me.needs_terms_acceptance) {
            setConsentAccepted(false);
          }
          const stored = window.localStorage.getItem(PROFILE_STORAGE_KEY);
          if (
            !me.needs_terms_acceptance &&
            window.sessionStorage.getItem("rumzhi_consent") === "accepted" &&
            loaded &&
            (!stored || !loaded.profiles[stored]) &&
            parseRoute(window.location.pathname).name === "home"
          ) {
            syncRoute("/select-exam", true);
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

    void boot();
    return () => controller.abort();
  }, [loadCatalog, loadUserExams, syncRoute]);

  useEffect(() => {
    if (splashMinDone) {
      return;
    }
    const timer = window.setTimeout(() => {
      setSplashMinDone(true);
    }, SPLASH_MIN_MS);
    return () => window.clearTimeout(timer);
  }, [splashMinDone]);

  const showSplash = !splashMinDone;

  useEffect(() => {
    if (showSplash || !splashMounted) {
      return;
    }
    const exitDelay = isSplashDisabled() ? 0 : SPLASH_EXIT_MS;
    const timer = window.setTimeout(() => {
      setSplashMounted(false);
    }, exitDelay);
    return () => window.clearTimeout(timer);
  }, [showSplash, splashMounted]);

  // Fetch deep-linked resource whenever route changes (supports F5 refresh & resume).
  useEffect(() => {
    if (!authChecked || !user) {
      return;
    }
    const controller = new AbortController();

    if (route.name === "mock") {
      if (activeMock?.mock_id === route.id) {
        return;
      }
      setMockLoadError(null);
      fetch(`/api/mock/${route.id}`, {
        signal: controller.signal,
        credentials: "include",
      })
        .then(async (res) => {
          if (!res.ok) throw new Error("Could not find that saved mock exam.");
          return (await res.json()) as MockExamState;
        })
        .then((data) => {
          setActiveMock(data);
        })
        .catch((err: unknown) => {
          if (err instanceof DOMException && err.name === "AbortError") return;
          setActiveMock(null);
          setMockLoadError(
            err instanceof Error ? err.message : "Could not load mock exam.",
          );
        });
    } else if (
      route.name === "lesen" ||
      route.name === "hoeren" ||
      route.name === "schreiben"
    ) {
      if (activeAttempt?.attempt_id === route.id) {
        return;
      }
      setAttemptLoadError(null);
      fetch(`/api/attempts/${route.id}`, {
        signal: controller.signal,
        credentials: "include",
      })
        .then(async (res) => {
          if (!res.ok) throw new Error("Could not find that saved session.");
          return (await res.json()) as AttemptStateResponse;
        })
        .then((data) => {
          setActiveAttempt(data);
        })
        .catch((err: unknown) => {
          if (err instanceof DOMException && err.name === "AbortError") return;
          setActiveAttempt(null);
          setAttemptLoadError(
            err instanceof Error ? err.message : "Could not load session.",
          );
        });
    } else if (route.name === "report") {
      if (activeReport?.id === route.id) {
        return;
      }
      setReportLoadError(null);
      fetch(`/api/sessions/${route.id}/report`, {
        signal: controller.signal,
        credentials: "include",
      })
        .then(async (res) => {
          if (!res.ok) throw new Error("Could not find that saved report.");
          return (await res.json()) as SessionReportRecord;
        })
        .then((record) => {
          if (!record.report) {
            setReportLoadError("No report was saved for that session.");
            setActiveReport(null);
            return;
          }
          setActiveReport({
            id: record.session.id,
            report: record.report,
            turns: record.turns,
            startedAt: record.session.started_at,
          });
        })
        .catch((err: unknown) => {
          if (err instanceof DOMException && err.name === "AbortError") return;
          setActiveReport(null);
          setReportLoadError(
            err instanceof Error ? err.message : "Could not load report.",
          );
        });
    }

    return () => controller.abort();
  }, [authChecked, user, route, activeMock?.mock_id, activeAttempt?.attempt_id, activeReport?.id]);

  const activeProfileId =
    selectedProfileId || catalogData?.default_profile_id || "de-goethe-a2";
  const activeProfile = catalogData?.profiles[activeProfileId] ?? null;

  useEffect(() => {
    const isGenericRoute =
      !user ||
      route.name === "about" ||
      route.name === "community" ||
      route.name === "select-exam";
    if (typeof document !== "undefined") {
      document.title =
        !isGenericRoute && activeProfile
          ? `Rumzhi — ${activeProfile.display_name}`
          : "Rumzhi — For exams and everyday";
    }
  }, [user, route.name, activeProfile]);

  async function handleLoginSuccess(
    loggedInUser: AuthUserSummary,
    chosenProfileId?: string,
  ) {
    setUser(loggedInUser.display_name);
    setAuthUser(loggedInUser);
    const [loaded] = await Promise.all([loadCatalog(), loadUserExams()]);
    if (loggedInUser.needs_terms_acceptance) {
      setConsentAccepted(false);
      return;
    }
    setConsentAccepted(true);
    window.sessionStorage.setItem("rumzhi_consent", "accepted");
    if (chosenProfileId && loaded?.profiles[chosenProfileId]) {
      window.localStorage.setItem(PROFILE_STORAGE_KEY, chosenProfileId);
      setSelectedProfileId(chosenProfileId);
      syncRoute("/");
      return;
    }
    const stored = window.localStorage.getItem(PROFILE_STORAGE_KEY);
    if (stored && loaded?.profiles[stored]) {
      setSelectedProfileId(stored);
      syncRoute("/");
    } else {
      syncRoute("/select-exam");
    }
  }

  async function handleLogout() {
    await fetch("/api/auth/logout", {
      method: "POST",
      credentials: "include",
    });
    setUser(null);
    setAuthUser(null);
    setEnrolledIds([]);
    setActiveReport(null);
    setReportLoadError(null);
    setActiveAttempt(null);
    setAttemptLoadError(null);
    setActiveMock(null);
    setMockLoadError(null);
    syncRoute("/", true);
  }

  function handleConsentAccepted() {
    window.sessionStorage.setItem("rumzhi_consent", "accepted");
    setConsentAccepted(true);
    if (authUser?.id && authUser.needs_terms_acceptance) {
      void fetch("/api/auth/accept-terms", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        credentials: "include",
        body: JSON.stringify({ accepted_terms_and_age: true }),
      })
        .then(async (res) => {
          if (res.ok) {
            const updated = (await res.json()) as AuthUserSummary;
            setAuthUser(updated);
          }
        })
        .catch(() => undefined);
    }
    const stored = window.localStorage.getItem(PROFILE_STORAGE_KEY);
    if (stored && catalogData?.profiles[stored]) {
      setSelectedProfileId(stored);
      syncRoute("/");
    } else {
      syncRoute("/select-exam");
    }
  }

  function handleProfileSelected(profileId: string) {
    window.localStorage.setItem(PROFILE_STORAGE_KEY, profileId);
    setSelectedProfileId(profileId);
    setEnrolledIds((prev) =>
      prev.includes(profileId) ? prev : [...prev, profileId],
    );
    void fetch("/api/user/exams/active", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      credentials: "include",
      body: JSON.stringify({ profile_id: profileId, set_active: true }),
    }).catch(() => undefined);
    if (route.name === "select-exam") {
      syncRoute("/");
    }
  }

  function openHome() {
    setReportLoadError(null);
    setActiveAttempt(null);
    setAttemptLoadError(null);
    setActiveMock(null);
    setMockLoadError(null);
    syncRoute("/");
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
        if (body.detail) detail = body.detail;
      } catch {
        // Ignore parse error on non-JSON response.
      }
      throw new Error(detail);
    }
    const mockData = (await res.json()) as MockExamState;
    setActiveMock(mockData);
    setMockLoadError(null);
    syncRoute(`/mock/${mockData.mock_id}`);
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
        if (body.detail) detail = body.detail;
      } catch {
        // Ignore parse error on non-JSON response.
      }
      throw new Error(detail);
    }
    const attempt = (await res.json()) as AttemptStateResponse;
    setActiveAttempt(attempt);
    setAttemptLoadError(null);
    syncRoute(`/${module}/${attempt.attempt_id}`);
  }

  function handleExamReportReady(
    report: ExamReportData,
    sessionId: string | null,
  ) {
    setReportLoadError(null);
    setActiveReport({ id: sessionId ?? undefined, report });
    if (sessionId) {
      syncRoute(`/report/${sessionId}`);
    } else {
      syncRoute("/history");
    }
  }

  function handleOpenStoredReport(record: SessionReportRecord) {
    if (!record.report) {
      return;
    }
    setReportLoadError(null);
    setActiveReport({
      id: record.session.id,
      report: record.report,
      turns: record.turns,
      startedAt: record.session.started_at,
    });
    syncRoute(`/report/${record.session.id}`);
  }

  const distractionFree =
    route.name === "sprechen" ||
    route.name === "simulation" ||
    route.name === "mock" ||
    route.name === "lesen" ||
    route.name === "hoeren" ||
    route.name === "schreiben";

  const showConsentGate =
    authChecked &&
    user &&
    (Boolean(authUser?.needs_terms_acceptance) || !consentAccepted) &&
    route.name !== "about" &&
    route.name !== "community" &&
    route.name !== "terms" &&
    route.name !== "privacy" &&
    route.name !== "licences";

  const enrolledExams: SwitcherExamOption[] = catalogData
    ? (enrolledIds.length > 0 ? enrolledIds : [activeProfileId])
        .filter((pid) => Boolean(catalogData.profiles[pid]))
        .map((pid) => ({
          id: pid,
          label: catalogData.profiles[pid]!.short_label,
          active: pid === activeProfileId,
        }))
    : [];

  return (
    <TooltipProvider>
      {splashMounted && <LoadingSplash fullscreen exiting={!showSplash} />}
      <AppShell
        route={route}
        onNavigate={(path) => syncRoute(path)}
        user={user}
        avatarId={authUser?.avatar_id ?? null}
        profileLabel={activeProfile?.short_label ?? null}
        enrolledExams={enrolledExams}
        onSelectExam={handleProfileSelected}
        disclaimerText={
          activeProfile?.disclaimer_text ??
          activeProfile?.non_affiliation_notice ??
          null
        }
        healthText={health ? `${health.message} (${health.env})` : null}
        healthError={healthError}
        distractionFree={distractionFree || Boolean(showConsentGate)}
        onSwitchProfile={() => syncRoute("/select-exam")}
        onLogout={() => void handleLogout()}
      >
        <Suspense fallback={<LoadingSplash />}>
        <div
          key={!user ? "login" : showConsentGate ? "consent" : route.name}
          className="rz-enter"
        >

          {route.name === "terms" && (
            <TermsPage onBack={() => syncRoute("/")} />
          )}

          {route.name === "privacy" && (
            <PrivacyPage onBack={() => syncRoute("/")} />
          )}

          {route.name === "licences" && (
            <LicencesPage onBack={() => syncRoute("/")} />
          )}

          {authChecked &&
            !user &&
            route.name !== "terms" &&
            route.name !== "privacy" &&
            route.name !== "licences" && (
            <div className="flex min-h-[calc(100vh-11rem)] items-center justify-center">
              <div className="rz-card w-full max-w-2xl p-6 sm:p-10">
                <h1 className="text-2xl font-bold tracking-tight sm:text-3xl" style={{ color: "var(--rz-ink)" }}>
                  <BrandWordmark sizePx={30} />
                </h1>
                <p className="mt-2 text-sm font-medium" style={{ color: "var(--rz-text-muted)" }}>
                  {UI_STRINGS.loginSubtitle}
                </p>
                <Login
                  catalog={catalogData?.catalog ?? null}
                  onSuccess={(u, pid) => void handleLoginSuccess(u, pid)}
                  onOpenTerms={() => syncRoute("/terms")}
                />
              </div>
            </div>
          )}

          {showConsentGate && (
            <div className="flex min-h-[calc(100vh-11rem)] items-center justify-center">
              <div className="rz-card w-full max-w-4xl p-6 sm:p-8">
                <Consent displayName={user} onAccept={handleConsentAccepted} />
              </div>
            </div>
          )}

          {authChecked && user && !showConsentGate && route.name === "select-exam" && catalogData && (
            <div className="flex min-h-[calc(100vh-11rem)] items-center justify-center">
              <div className="w-full max-w-4xl">
                <ProfileSelector
                  catalog={catalogData.catalog}
                  profiles={catalogData.profiles}
                  initialProfileId={activeProfileId}
                  onConfirm={handleProfileSelected}
                />
              </div>
            </div>
          )}

          {authChecked && user && !showConsentGate && route.name === "select-exam" && !catalogData && (
            <LoadingSplash />
          )}

          {authChecked && user && !showConsentGate && route.name === "home" && (
            <Lobby
              displayName={user}
              profileId={activeProfileId}
              profile={activeProfile}
              profileLabel={activeProfile?.display_name ?? "Active Exam Profile"}
              onStartExam={() => syncRoute("/sprechen")}
              onStartAttempt={handleStartAttempt}
              onStartMock={handleStartMock}
              onOpenDashboard={() => syncRoute("/dashboard")}
              onOpenHistory={() => syncRoute("/history")}
              onOpenMocks={() => syncRoute("/mocks")}
              onOpenSimulations={() => syncRoute("/simulations")}
              onNavigate={(path) => syncRoute(path)}
            />
          )}

          {authChecked && user && !showConsentGate && route.name === "mocks" && (
            <MockExamsPage
              profileId={activeProfileId}
              profile={activeProfile}
              timeZone={authUser?.timezone}
              onStartMock={handleStartMock}
              onStartSingleModule={handleStartAttempt}
              onStartSpeakingExam={() => syncRoute("/sprechen")}
              onOpenMock={(id) => syncRoute(`/mock/${id}`)}
            />
          )}

          {authChecked && user && !showConsentGate && route.name === "simulations" && (
            <SimulationsPage
              profileId={activeProfileId}
              profileLabel={activeProfile?.display_name ?? null}
              onStartScenario={(scenarioId) =>
                syncRoute(`/simulations/${encodeURIComponent(scenarioId)}`)
              }
            />
          )}

          {authChecked && user && !showConsentGate && route.name === "simulation" && (
            <SimulationRoom
              key={route.id}
              scenarioId={route.id}
              profileId={activeProfileId}
              speechRecognitionLang={activeProfile?.locale.speech_recognition_lang}
              ttsVoiceLang={activeProfile?.locale.tts_voice_lang}
              onExit={() => syncRoute("/simulations")}
              onOpenHistory={() => syncRoute("/history")}
            />
          )}

          {authChecked && user && !showConsentGate && route.name === "community" && (
            <CommunityPage />
          )}

          {authChecked && user && !showConsentGate && route.name === "about" && (
            <AboutPage
              profile={activeProfile}
              onNavigate={(path) => syncRoute(path)}
            />
          )}

          {authChecked && user && !showConsentGate && route.name === "profile" && (
            <ProfilePage
              authUser={authUser}
              catalog={catalogData?.catalog ?? null}
              enrolledIds={enrolledIds.length > 0 ? enrolledIds : [activeProfileId]}
              activeProfileId={activeProfileId}
              onUserUpdated={(updated) => {
                setAuthUser(updated);
                setUser(updated.display_name);
              }}
              onExamsUpdated={(ids, nextActive) => {
                setEnrolledIds(ids);
                if (nextActive) {
                  window.localStorage.setItem(PROFILE_STORAGE_KEY, nextActive);
                  setSelectedProfileId(nextActive);
                }
              }}
              onBack={openHome}
            />
          )}

          {authChecked && user && !showConsentGate && route.name === "preferences" && (
            <PreferencesPage
              authUser={authUser}
              onUserUpdated={(updated) => {
                setAuthUser(updated);
                setUser(updated.display_name);
              }}
              onBack={openHome}
            />
          )}

          {authChecked && user && !showConsentGate && route.name === "mock" && activeMock && (
            <div className="rz-card p-4 sm:p-6">
              <MockExamRunner
                key={activeMock.mock_id}
                initialMock={activeMock}
                profileId={activeProfileId}
                speechRecognitionLang={activeProfile?.locale.speech_recognition_lang}
                ttsVoiceLang={activeProfile?.locale.tts_voice_lang}
                onExitLobby={openHome}
                onOpenDashboard={() => syncRoute("/dashboard")}
              />
            </div>
          )}

          {authChecked && user && !showConsentGate && route.name === "mock" && !activeMock && (
            <div className="rz-card space-y-3 p-5 text-sm" style={{ color: "var(--rz-text-muted)" }}>
              <p>{mockLoadError ?? "Loading saved mock exam..."}</p>
              <button type="button" onClick={openHome} className="rz-btn rz-btn-primary rz-btn-sm">
                Back to home
              </button>
            </div>
          )}

          {authChecked && user && !showConsentGate && route.name === "dashboard" && (
            <div className="rz-card p-4 sm:p-6">
              <Dashboard
                profileId={activeProfileId}
                profile={activeProfile}
                profileLabel={activeProfile?.display_name}
                timeZone={authUser?.timezone}
                onBackToLobby={openHome}
                onOpenMock={(id) => syncRoute(`/mock/${id}`)}
              />
            </div>
          )}

          {authChecked && user && !showConsentGate && route.name === "lesen" && activeAttempt && (
            <div className="rz-card p-4 sm:p-6">
              <LesenPlayer
                key={activeAttempt.attempt_id}
                initialAttempt={activeAttempt}
                onExitLobby={openHome}
              />
            </div>
          )}

          {authChecked && user && !showConsentGate && route.name === "hoeren" && activeAttempt && (
            <div className="rz-card p-4 sm:p-6">
              <HoerenPlayer
                key={activeAttempt.attempt_id}
                initialAttempt={activeAttempt}
                ttsVoiceLang={activeProfile?.locale.tts_voice_lang}
                onExitLobby={openHome}
              />
            </div>
          )}

          {authChecked && user && !showConsentGate && route.name === "schreiben" && activeAttempt && (
            <div className="rz-card p-4 sm:p-6">
              <SchreibenPlayer
                key={activeAttempt.attempt_id}
                initialAttempt={activeAttempt}
                onExitLobby={openHome}
              />
            </div>
          )}

          {authChecked &&
            user &&
            !showConsentGate &&
            (route.name === "lesen" ||
              route.name === "hoeren" ||
              route.name === "schreiben") &&
            !activeAttempt && (
              <div className="rz-card space-y-3 p-5 text-sm" style={{ color: "var(--rz-text-muted)" }}>
                <p>{attemptLoadError ?? "Loading saved session..."}</p>
                <button type="button" onClick={openHome} className="rz-btn rz-btn-primary rz-btn-sm">
                  Back to home
                </button>
              </div>
            )}

          {authChecked && user && !showConsentGate && route.name === "sprechen" && (
            <div className="rz-card p-4 sm:p-6">
              <ExamRoom
                profileId={activeProfileId}
                speechRecognitionLang={activeProfile?.locale.speech_recognition_lang}
                ttsVoiceLang={activeProfile?.locale.tts_voice_lang}
                onExitLobby={openHome}
                onReportReady={handleExamReportReady}
              />
            </div>
          )}

          {authChecked && user && !showConsentGate && route.name === "history" && (
            <History
              profileId={activeProfileId}
              timeZone={authUser?.timezone}
              onBackToLobby={openHome}
              onNavigate={(path) => syncRoute(path)}
              onOpenReport={handleOpenStoredReport}
            />
          )}

          {authChecked && user && !showConsentGate && route.name === "report" && activeReport && (
            <div className="rz-card p-4 sm:p-6">
              {isSimulationReport(activeReport.report) ? (
                <SimulationReportView
                  report={activeReport.report}
                  turns={activeReport.turns}
                  startedAt={activeReport.startedAt}
                  onBack={() => syncRoute("/simulations")}
                  onOpenHistory={() => syncRoute("/history")}
                />
              ) : (
                <Report
                  report={activeReport.report}
                  turns={activeReport.turns}
                  startedAt={activeReport.startedAt}
                  onBackToLobby={openHome}
                  onOpenHistory={() => syncRoute("/history")}
                />
              )}
            </div>
          )}

          {authChecked && user && !showConsentGate && route.name === "report" && !activeReport && (
            <div className="rz-card space-y-3 p-5 text-sm" style={{ color: "var(--rz-text-muted)" }}>
              <p>{reportLoadError ?? "Loading saved feedback report..."}</p>
              <button type="button" onClick={openHome} className="rz-btn rz-btn-primary rz-btn-sm">
                Back to home
              </button>
            </div>
          )}
        </div>
        </Suspense>
      </AppShell>
    </TooltipProvider>
  );
}

export default App;
