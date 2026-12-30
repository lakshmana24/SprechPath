import { useEffect, useState } from "react";
import { formatDateTimeInZone } from "../lib/time";
import type { ModuleSetSummary, ModulesResponse, PublicExamProfile } from "../lib/ws";
import {
  Badge,
  Button,
  Card,
  EmptyState,
  ErrorState,
  PageHeader,
  Select,
  Skeleton,
  type BadgeTone,
} from "./ui";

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
  timeZone?: string | null;
  onStartMock: () => Promise<void>;
  onStartSingleModule?: (
    module: "lesen" | "hoeren" | "schreiben",
    setId: string | null,
    mode: "exam",
  ) => Promise<void>;
  onStartSpeakingExam?: () => void;
  onOpenMock: (mockId: string) => void;
}

function isWrittenModule(key: string): key is "lesen" | "hoeren" | "schreiben" {
  return key === "lesen" || key === "hoeren" || key === "schreiben";
}

function accentFor(key: string, type?: string | null): BadgeTone {
  if (
    type === "reading" ||
    type === "listening" ||
    type === "writing" ||
    type === "speaking"
  ) {
    return type;
  }
  if (
    key === "lesen" ||
    key === "hoeren" ||
    key === "schreiben" ||
    key === "sprechen"
  ) {
    return key;
  }
  return "mock";
}

export function MockExamsPage({
  profileId,
  profile,
  timeZone,
  onStartMock,
  onStartSingleModule,
  onStartSpeakingExam,
  onOpenMock,
}: MockExamsPageProps) {
  const [mocks, setMocks] = useState<MockHistoryEntry[]>([]);
  const [setsByModule, setSetsByModule] = useState<Record<string, ModuleSetSummary[]>>({});
  const [allowUnapproved, setAllowUnapproved] = useState(false);
  const [selectedSetByMod, setSelectedSetByMod] = useState<Record<string, string>>({});
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [starting, setStarting] = useState(false);
  const [startingMod, setStartingMod] = useState<string | null>(null);
  const [startError, setStartError] = useState<string | null>(null);

  useEffect(() => {
    const controller = new AbortController();
    setLoading(true);
    setError(null);
    const qs = encodeURIComponent(profileId);
    Promise.all([
      fetch(`/api/history?profile=${qs}&kind=mock`, {
        signal: controller.signal,
        credentials: "include",
      }).then(async (res) => {
        if (!res.ok) throw new Error(`HTTP ${res.status}`);
        return (await res.json()) as { items: MockHistoryEntry[] };
      }),
      fetch(`/api/modules?profile=${qs}`, {
        signal: controller.signal,
        credentials: "include",
      })
        .then(async (res) =>
          res.ok ? ((await res.json()) as ModulesResponse) : null,
        )
        .catch(() => null),
    ])
      .then(([histData, modData]) => {
        setMocks(histData.items ?? []);
        if (modData) {
          setSetsByModule({
            lesen: modData.modules.lesen ?? [],
            hoeren: modData.modules.hoeren ?? [],
            schreiben: modData.modules.schreiben ?? [],
          });
          setAllowUnapproved(Boolean(modData.allow_unapproved));
        }
      })
      .catch((err: unknown) => {
        if (err instanceof DOMException && err.name === "AbortError") return;
        setError("Could not load past mock exams.");
      })
      .finally(() => setLoading(false));

    return () => controller.abort();
  }, [profileId]);

  async function handleStartFull() {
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

  async function handleStartSingle(mod: "lesen" | "hoeren" | "schreiben") {
    if (!onStartSingleModule) return;
    setStartingMod(mod);
    setStartError(null);
    try {
      const chosen = selectedSetByMod[mod] ?? "random";
      await onStartSingleModule(
        mod,
        chosen === "random" ? null : chosen,
        "exam",
      );
    } catch (err) {
      setStartError(
        err instanceof Error ? err.message : "Could not start module exam.",
      );
    } finally {
      setStartingMod(null);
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
        title="Mock Exams"
        description="Sit a full mock exam under timed rules, or practise a single module with exam timers and play limits."
      />

      {startError && <ErrorState title="Could not start exam" message={startError} />}

      {/* Option 1: Full mock exam */}
      <Card accent="mock" className="space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="space-y-1">
            <Badge tone="mock">Option 1 · Full exam</Badge>
            <h2 className="text-lg font-bold" style={{ color: "var(--rz-ink)" }}>
              Full mock exam
            </h2>
            <p className="text-sm" style={{ color: "var(--rz-text-secondary)" }}>
              Complete all {modules.length} modules in sequence with break screens,
              server-enforced timers, play-count limits, and a combined practice
              estimate (~{profile?.mock_exam?.estimated_minutes ?? 105} min).
            </p>
          </div>
          <Button
            variant="primary"
            disabled={starting}
            onClick={() => void handleStartFull()}
          >
            {starting ? "Starting mock..." : "Start full mock exam"}
          </Button>
        </div>

        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
          {modules.map(([key, spec]) => (
            <div
              key={key}
              className="rounded-xl border p-3 text-xs"
              style={{
                backgroundColor: "var(--rz-surface-subtle)",
                borderColor: "var(--rz-border)",
              }}
            >
              <p className="font-bold" style={{ color: "var(--rz-ink)" }}>
                {spec.display_name || spec.label}
              </p>
              <p
                className="mt-0.5"
                style={{
                  color: "var(--rz-text-muted)",
                  fontFamily: "var(--rz-font-mono)",
                }}
              >
                {spec.timer_minutes} min · /{spec.max_scaled} pts
              </p>
            </div>
          ))}
        </div>
      </Card>

      {/* Option 2: Single module (timed exam rules) */}
      <section className="space-y-3">
        <div>
          <Badge tone="neutral">Option 2 · Timed module</Badge>
          <h2 className="mt-1.5 text-lg font-bold" style={{ color: "var(--rz-ink)" }}>
            Single module (exam rules)
          </h2>
          <p className="text-sm" style={{ color: "var(--rz-text-muted)" }}>
            One module at a time with official-style timer and audio play limits.
          </p>
        </div>

        <div className="grid grid-cols-1 gap-4 md:grid-cols-2 2xl:grid-cols-4">
          {modules.map(([key, spec]) => {
            const tone = accentFor(key, spec.type);
            const isWritten = isWrittenModule(key);
            const sets = isWritten ? setsByModule[key] ?? [] : [];
            const hasPlayable =
              !isWritten || sets.some((s) => allowUnapproved || s.approved_items > 0);
            const label = spec.display_name || spec.label;

            return (
              <Card
                key={key}
                accent={
                  tone === "reading" ||
                  tone === "listening" ||
                  tone === "writing" ||
                  tone === "speaking" ||
                  tone === "lesen" ||
                  tone === "hoeren" ||
                  tone === "schreiben" ||
                  tone === "sprechen"
                    ? tone
                    : "mock"
                }
                className="flex flex-col justify-between gap-4"
              >
                <div className="space-y-2">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <h3 className="text-base font-bold" style={{ color: "var(--rz-ink)" }}>
                      {label}
                    </h3>
                    <Badge tone={tone}>
                      {spec.timer_minutes}m · /{spec.max_scaled} pts
                    </Badge>
                  </div>
                  {spec.description && (
                    <p className="text-xs" style={{ color: "var(--rz-text-secondary)" }}>
                      {spec.description}
                    </p>
                  )}
                  {isWritten && (
                    <Select
                      label="Set"
                      value={selectedSetByMod[key] ?? "random"}
                      onValueChange={(v) =>
                        setSelectedSetByMod((prev) => ({ ...prev, [key]: v }))
                      }
                      disabled={!hasPlayable || startingMod === key}
                      options={[
                        { value: "random", label: "Random full set" },
                        ...sets.map((s) => ({
                          value: s.set_id,
                          label: `${s.set_id} (${s.approved_items}/${s.expected_items})`,
                          disabled: !(allowUnapproved || s.approved_items > 0),
                        })),
                      ]}
                    />
                  )}
                </div>

                {isWritten ? (
                  <Button
                    variant="secondary"
                    disabled={!hasPlayable || startingMod === key}
                    onClick={() => void handleStartSingle(key)}
                    className="w-full"
                  >
                    {startingMod === key
                      ? `Starting ${label}...`
                      : `Start ${label} (timed)`}
                  </Button>
                ) : (
                  <Button
                    variant="secondary"
                    onClick={() => onStartSpeakingExam?.()}
                    className="w-full"
                  >
                    Start {label} (exam)
                  </Button>
                )}
              </Card>
            );
          })}
        </div>
      </section>

      {/* Scoring & pass rule card */}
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

      {/* Past mock exams */}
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
              <Button variant="primary" disabled={starting} onClick={() => void handleStartFull()}>
                Start full mock exam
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
                      {formatDateTimeInZone(m.started_at, timeZone)}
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
