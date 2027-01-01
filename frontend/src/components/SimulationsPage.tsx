import { useEffect, useState } from "react";
import type { SimCategory, SimulationScenario } from "../lib/ws";
import { HeartBurstOverlay } from "./ui/HeartEffects";
import {
  Badge,
  Button,
  Card,
  EmptyState,
  ErrorState,
  PageHeader,
  Skeleton,
} from "./ui";

interface SimulationsPageProps {
  profileId: string;
  profileLabel?: string | null;
  onStartScenario: (scenarioId: string) => void;
}

const CATEGORIES: ("All" | SimCategory)[] = [
  "All",
  "Housing",
  "University",
  "Daily life",
  "Health",
  "Travel",
  "Work",
];

export function SimulationsPage({
  profileId,
  profileLabel,
  onStartScenario,
}: SimulationsPageProps) {
  const [scenarios, setScenarios] = useState<SimulationScenario[]>([]);
  const [category, setCategory] = useState<"All" | SimCategory>("All");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [allowUnapproved, setAllowUnapproved] = useState(false);
  const [isOwner, setIsOwner] = useState(false);
  const [approvingId, setApprovingId] = useState<string | null>(null);
  const [burstOrigin, setBurstOrigin] = useState<{ x: number; y: number } | null>(
    null,
  );

  useEffect(() => {
    const controller = new AbortController();
    setLoading(true);
    setError(null);

    fetch(`/api/simulations?profile=${encodeURIComponent(profileId)}`, {
      signal: controller.signal,
      credentials: "include",
    })
      .then(async (res) => {
        if (!res.ok) {
          throw new Error(`HTTP ${res.status}`);
        }
        return (await res.json()) as {
          scenarios: SimulationScenario[];
          allow_unapproved: boolean;
          is_owner?: boolean;
        };
      })
      .then((data) => {
        setScenarios(data.scenarios ?? []);
        setAllowUnapproved(Boolean(data.allow_unapproved));
        setIsOwner(Boolean(data.is_owner));
      })
      .catch((err: unknown) => {
        if (err instanceof DOMException && err.name === "AbortError") {
          return;
        }
        setError("Could not load speaking simulation scenarios.");
      })
      .finally(() => {
        setLoading(false);
      });

    return () => controller.abort();
  }, [profileId]);

  async function handleApprove(scenarioId: string) {
    setApprovingId(scenarioId);
    setError(null);
    try {
      const res = await fetch(
        `/api/owner/simulations/${encodeURIComponent(scenarioId)}/approve?profile=${encodeURIComponent(profileId)}`,
        { method: "POST", credentials: "include" },
      );
      if (!res.ok) {
        const body = (await res.json().catch(() => ({}))) as { detail?: string };
        throw new Error(body.detail || "Could not approve scenario.");
      }
      const updated = (await res.json()) as SimulationScenario;
      setScenarios((prev) =>
        prev.map((sc) => (sc.id === updated.id ? updated : sc)),
      );
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not approve scenario.");
    } finally {
      setApprovingId(null);
    }
  }

  const filtered =
    category === "All"
      ? scenarios
      : scenarios.filter((sc) => sc.category === category);

  return (
    <div className="rz-enter space-y-6">
      <HeartBurstOverlay
        origin={burstOrigin}
        onComplete={() => {
          setBurstOrigin(null);
          onStartScenario("love");
        }}
      />
      <PageHeader
        badge={profileLabel ?? "Simulations"}
        badgeTone="sim"
        title="Everyday Speaking Simulations"
        description="Ungraded real-life speaking scenarios with an AI persona, clear communicative goals, optional hint phrases, and plain-language feedback."
      />

      <div
        role="group"
        aria-label="Filter scenarios by category"
        className="flex flex-wrap gap-2"
      >
        {CATEGORIES.map((cat) => {
          const active = category === cat;
          return (
            <button
              key={cat}
              type="button"
              aria-pressed={active}
              onClick={() => setCategory(cat)}
              className="min-h-[40px] rounded-full px-3.5 py-1.5 text-xs font-semibold transition-colors"
              style={{
                backgroundColor: active
                  ? "var(--rz-brand)"
                  : "var(--rz-surface)",
                color: active ? "var(--rz-brand-fg)" : "var(--rz-text-secondary)",
                border: active
                  ? "1px solid var(--rz-brand)"
                  : "1px solid var(--rz-border)",
              }}
            >
              {cat}
            </button>
          );
        })}
      </div>

      {error && <ErrorState message={error} />}

      {loading && (
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2 lg:grid-cols-3 2xl:grid-cols-4">
          {[1, 2, 3].map((k) => (
            <Card key={k} className="space-y-3">
              <Skeleton height={18} width="40%" />
              <Skeleton height={22} width="80%" />
              <Skeleton height={44} />
              <Skeleton height={36} width="50%" />
            </Card>
          ))}
        </div>
      )}

      {!loading && !error && filtered.length === 0 && (
        <Card>
          <EmptyState
            title={
              scenarios.length === 0 && !allowUnapproved
                ? "Scenarios awaiting approval"
                : "No scenarios match this category"
            }
            description={
              scenarios.length === 0 && !allowUnapproved
                ? "All drafted real-life scenarios remain unapproved until reviewed. Enable ALLOW_UNAPPROVED_CONTENT in local dev or approve scenarios to practise."
                : "Select All or another category to see available everyday speaking scenarios."
            }
            action={
              category !== "All" ? (
                <Button variant="secondary" onClick={() => setCategory("All")}>
                  Show all scenarios
                </Button>
              ) : undefined
            }
          />
        </Card>
      )}

      {!loading && !error && filtered.length > 0 && (
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2 lg:grid-cols-3 2xl:grid-cols-4">
          {filtered.map((sc) => (
            <Card
              key={sc.id}
              accent={sc.id === "love" ? "sprechen" : undefined}
              className="flex flex-col justify-between gap-4"
            >
              <div className="space-y-2.5">
                <div className="flex flex-wrap items-center gap-1.5">
                  <Badge tone={sc.id === "love" ? "sprechen" : "sim"}>
                    {sc.id === "love" ? "❤️ Love" : sc.category}
                  </Badge>
                  <Badge tone="neutral">{sc.difficulty}</Badge>
                  <Badge tone="neutral">~{sc.estimated_minutes} min</Badge>
                  {sc.status !== "approved" && (
                    <Badge tone="warning">Draft</Badge>
                  )}
                </div>
                <h2
                  className="text-base font-bold leading-snug"
                  style={{ color: "var(--rz-ink)" }}
                >
                  {sc.title}
                </h2>
                <p
                  className="text-sm leading-relaxed"
                  style={{ color: "var(--rz-text-muted)" }}
                >
                  {sc.setting}
                </p>
                <p
                  className="text-xs font-medium"
                  style={{ color: "var(--rz-text-secondary)" }}
                >
                  Role: {sc.persona_role} · {sc.goals.length} goals
                </p>
              </div>

              <div className="flex flex-col gap-2 pt-1">
                <Button
                  variant="primary"
                  size="sm"
                  className="w-full"
                  disabled={Boolean(burstOrigin)}
                  onClick={(e) => {
                    if (sc.id === "love") {
                      const rect = e.currentTarget.getBoundingClientRect();
                      setBurstOrigin({
                        x: rect.left + rect.width / 2,
                        y: rect.top + rect.height / 2,
                      });
                    } else {
                      onStartScenario(sc.id);
                    }
                  }}
                >
                  Start scenario
                </Button>
                {isOwner && sc.status !== "approved" && (
                  <Button
                    variant="secondary"
                    size="sm"
                    disabled={approvingId === sc.id}
                    className="w-full"
                    onClick={() => void handleApprove(sc.id)}
                  >
                    {approvingId === sc.id ? "Approving..." : "Approve"}
                  </Button>
                )}
              </div>
            </Card>
          ))}

          {/* Future Environment feature card: label + Coming soon badge only (All tab only) */}
          {category === "All" && (
            <Card className="flex items-center justify-between gap-3">
              <span className="text-base font-bold" style={{ color: "var(--rz-ink)" }}>
                Environment
              </span>
              <Badge tone="neutral">Coming soon</Badge>
            </Card>
          )}
        </div>
      )}
    </div>
  );
}
