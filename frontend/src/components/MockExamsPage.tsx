import { useEffect, useState } from "react";
import type { PublicExamProfile } from "../lib/ws";
import { Badge, Button, Card, EmptyState, ErrorState, PageHeader, Skeleton } from "./ui";

interface MockHistoryEntry {
  id: string;
  title: string;
  status: string;
  started_at: string;
  finished_at: string | null;
  score: number | null;
  max_score: number | null;
  passed: boolean | null;
  link: string | null;
}

interface MockExamsPageProps {
  profileId: string;
  profile: PublicExamProfile | null;
  onStartMock: () => Promise<void>;
  onOpenMock: (mockId: string) => void;
}

export function MockExamsPage({
  profileId,
  profile,
  onStartMock,
  onOpenMock,
}: MockExamsPageProps) {
  const [mocks, setMocks] = useState<MockHistoryEntry[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [starting, setStarting] = useState(false);
  const [startError, setStartError] = useState<string | null>(null);

  useEffect(() => {
    const controller = new AbortController();
    setLoading(true);
    setError(null);
    fetch(
      `/api/history?profile=${encodeURIComponent(profileId)}&kind=mock`,
      { signal: controller.signal, credentials: "include" },
    )
      .then(async (res) => {
        if (!res.ok) {
          throw new Error(`HTTP ${res.status}`);
        }
        return (await res.json()) as { items: MockHistoryEntry[] };
      })
      .then((data) => {
        setMocks(data.items ?? []);
      })
      .catch((err: unknown) => {
        if (err instanceof DOMException && err.name === "AbortError") return;
        setError("Could not load past mock exams.");
      })
      .finally(() => setLoading(false));

    return () => controller.abort();
  }, [profileId]);

  async function handleStart() {
    setStarting(true);
    setStartError(null);
    try {
      await onStartMock();
    } catch (err) {
      setStartError(
        err instanceof Error ? err.message : "Could not start full mock exam.",
      );
    } finally {
      setStarting(false);
    }
  }

  const modules = profile
    ? Object.entries(profile.modules).filter(([, spec]) => spec.enabled)
    : [];
  const totalMax = profile?.scoring.total_max ?? 100;
  const passTotal = profile?.scoring.pass_total ?? 60;

  return (
    <div className="rz-enter space-y-6">
      <PageHeader
        badge={profile?.display_name ?? "Mock Exams"}
        badgeTone="mock"
        title="Full Mock Exams"
        description="Complete all exam modules in sequence with break screens, server-enforced timers, play-count limits, and a combined practice estimate."
        actions={
          <Button variant="primary" disabled={starting} onClick={() => void handleStart()}>
            {starting ? "Starting mock..." : "Start full mock"}
          </Button>
        }
      />

      {startError && <ErrorState title="Could not start mock" message={startError} />}

      <section className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {modules.map(([key, spec]) => (
          <Card
            key={key}
            accent={
              key === "lesen" ||
              key === "hoeren" ||
              key === "schreiben" ||
              key === "sprechen"
                ? key
                : "mock"
            }
          >
            <p className="text-sm font-bold" style={{ color: "var(--rz-ink)" }}>
              {spec.display_name || spec.label}
            </p>
            <p
              className="mt-1 text-xs"
              style={{
                color: "var(--rz-text-muted)",
                fontFamily: "var(--rz-font-mono)",
              }}
            >
              {spec.timer_minutes} min · /{spec.max_scaled} pts
            </p>
            {spec.description && (
              <p className="mt-1.5 text-xs" style={{ color: "var(--rz-text-secondary)" }}>
                {spec.description}
              </p>
            )}
          </Card>
        ))}
      </section>

      <Card>
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h2 className="text-base font-bold" style={{ color: "var(--rz-ink)" }}>
              Scoring &amp; pass threshold
            </h2>
            <p className="mt-1 text-xs" style={{ color: "var(--rz-text-muted)" }}>
              Combined target: {passTotal} / {totalMax} points
              {profile
                ? ` (written min ${profile.scoring.pass_written_min}, oral min ${profile.scoring.pass_oral_min}).`
                : "."}{" "}
              {profile?.disclaimer_text ||
                profile?.non_affiliation_notice ||
                "Practice estimate only, not an official result."}
            </p>
          </div>
          <Badge tone="mock">
            {modules.length} modules · ~{profile?.mock_exam?.estimated_minutes ?? 105} min
          </Badge>
        </div>
      </Card>

      <section className="space-y-3">
        <h2 className="text-base font-bold" style={{ color: "var(--rz-ink)" }}>
          Past mock exams
        </h2>
        {loading && (
          <Card className="space-y-2">
            <Skeleton height={18} width="45%" />
            <Skeleton height={14} width="70%" />
          </Card>
        )}
        {error && <ErrorState message={error} />}
        {!loading && !error && mocks.length === 0 && (
          <EmptyState
            title="No mock exams yet"
            description="Start your first full mock exam to track combined readiness over time."
            action={
              <Button variant="primary" disabled={starting} onClick={() => void handleStart()}>
                Start full mock
              </Button>
            }
          />
        )}
        {!loading && !error && mocks.length > 0 && (
          <div className="space-y-2.5">
            {mocks.map((m) => (
              <Card
                key={m.id}
                className="flex flex-wrap items-center justify-between gap-3 py-4"
              >
                <div className="space-y-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="text-sm font-semibold" style={{ color: "var(--rz-ink)" }}>
                      {new Date(m.started_at).toLocaleString()}
                    </span>
                    <Badge
                      tone={
                        m.status === "completed"
                          ? m.passed
                            ? "success"
                            : "warning"
                          : "brand"
                      }
                    >
                      {m.status === "completed"
                        ? m.passed
                          ? "Estimated pass"
                          : "Below threshold"
                        : "In progress"}
                    </Badge>
                  </div>
                  <p
                    className="text-xs"
                    style={{
                      color: "var(--rz-text-muted)",
                      fontFamily: "var(--rz-font-mono)",
                    }}
                  >
                    {m.score !== null && m.max_score !== null
                      ? `${m.score} / ${m.max_score} pts`
                      : "Pending completion"}
                  </p>
                </div>
                <Button variant="secondary" size="sm" onClick={() => onOpenMock(m.id)}>
                  {m.status === "completed" ? "View results" : "Resume mock"}
                </Button>
              </Card>
            ))}
          </div>
        )}
      </section>
    </div>
  );
}
