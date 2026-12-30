import { useEffect, useState } from "react";
import { formatDateTimeInZone, formatDurationSeconds } from "../lib/time";
import type { SessionReportRecord } from "../lib/ws";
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

export interface UnifiedHistoryItem {
  id: string;
  kind: "lesen" | "hoeren" | "schreiben" | "sprechen" | "mock" | "simulation";
  profile_id: string;
  title: string;
  mode: string;
  status: string;
  started_at: string;
  finished_at: string | null;
  duration_seconds?: number | null;
  score: number | null;
  max_score: number | null;
  passed: boolean | null;
  link: string | null;
}

interface HistoryProps {
  profileId: string;
  timeZone?: string | null;
  onBackToLobby: () => void;
  onNavigate?: (path: string) => void;
  onOpenReport: (record: SessionReportRecord) => void;
}

const KIND_TONE: Record<UnifiedHistoryItem["kind"], BadgeTone> = {
  lesen: "lesen",
  hoeren: "hoeren",
  schreiben: "schreiben",
  sprechen: "sprechen",
  mock: "mock",
  simulation: "sim",
};

const KIND_LABEL: Record<UnifiedHistoryItem["kind"], string> = {
  lesen: "Lesen",
  hoeren: "Hören",
  schreiben: "Schreiben",
  sprechen: "Sprechen",
  mock: "Mock",
  simulation: "Simulation",
};

export function History({
  profileId,
  timeZone,
  onBackToLobby,
  onNavigate,
  onOpenReport,
}: HistoryProps) {
  const [items, setItems] = useState<UnifiedHistoryItem[]>([]);
  const [kindFilter, setKindFilter] = useState("all");
  const [daysFilter, setDaysFilter] = useState("all");
  const [scopeFilter, setScopeFilter] = useState<"active" | "all">("active");
  const [loading, setLoading] = useState(true);
  const [loadingId, setLoadingId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const controller = new AbortController();
    setLoading(true);
    setError(null);

    const params = new URLSearchParams({
      profile: scopeFilter === "all" ? "all" : profileId,
    });
    if (kindFilter !== "all") {
      params.set("kind", kindFilter);
    }
    if (daysFilter !== "all") {
      params.set("days", daysFilter);
    }

    fetch(`/api/history?${params.toString()}`, {
      signal: controller.signal,
      credentials: "include",
    })
      .then(async (res) => {
        if (!res.ok) {
          throw new Error(`HTTP ${res.status}`);
        }
        return (await res.json()) as { items: UnifiedHistoryItem[] };
      })
      .then((data) => {
        setItems(data.items ?? []);
      })
      .catch((err: unknown) => {
        if (err instanceof DOMException && err.name === "AbortError") {
          return;
        }
        setError("Could not load your unified history.");
      })
      .finally(() => {
        setLoading(false);
      });

    return () => controller.abort();
  }, [profileId, scopeFilter, kindFilter, daysFilter]);

  async function handleOpenItem(item: UnifiedHistoryItem) {
    if (!item.link) {
      return;
    }
    if (item.kind === "sprechen" || item.kind === "simulation") {
      setError(null);
      setLoadingId(item.id);
      try {
        const res = await fetch(`/api/sessions/${item.id}/report`, {
          credentials: "include",
        });
        if (!res.ok) {
          throw new Error(`HTTP ${res.status}`);
        }
        const record = (await res.json()) as SessionReportRecord;
        if (!record.report) {
          setError("No feedback report was saved for that session.");
          return;
        }
        onOpenReport(record);
      } catch {
        setError("Could not load that session report.");
      } finally {
        setLoadingId(null);
      }
      return;
    }
    if (onNavigate) {
      onNavigate(item.link);
    }
  }

  return (
    <div className="rz-enter space-y-6">
      <PageHeader
        badge="History"
        badgeTone="brand"
        title="Unified History"
        description="Every module attempt, speaking session, full mock, and simulation in one timeline."
        actions={
          <Button variant="secondary" size="sm" onClick={onBackToLobby}>
            Back to home
          </Button>
        }
      />

      <Card className="grid grid-cols-1 gap-4 sm:grid-cols-3">
        <Select
          label="Exam scope"
          value={scopeFilter}
          onValueChange={(v) => setScopeFilter(v === "all" ? "all" : "active")}
          options={[
            { value: "active", label: "Active exam only" },
            { value: "all", label: "All exams" },
          ]}
        />
        <Select
          label="Type"
          value={kindFilter}
          onValueChange={setKindFilter}
          options={[
            { value: "all", label: "All activities" },
            { value: "lesen", label: "Lesen" },
            { value: "hoeren", label: "Hören" },
            { value: "schreiben", label: "Schreiben" },
            { value: "sprechen", label: "Sprechen" },
            { value: "mock", label: "Mock Exams" },
            { value: "simulation", label: "Simulations" },
          ]}
        />
        <Select
          label="Date range"
          value={daysFilter}
          onValueChange={setDaysFilter}
          options={[
            { value: "all", label: "All time" },
            { value: "7", label: "Last 7 days" },
            { value: "30", label: "Last 30 days" },
            { value: "90", label: "Last 90 days" },
          ]}
        />
      </Card>

      {error && <ErrorState message={error} />}

      {loading && (
        <Card className="space-y-3">
          <Skeleton height={20} width="50%" />
          <Skeleton height={16} width="80%" />
          <Skeleton height={16} width="65%" />
        </Card>
      )}

      {!loading && !error && items.length === 0 && (
        <EmptyState
          title="No matching history entries"
          description="Try widening your filters or start a practice session from Home."
          action={
            <Button variant="primary" onClick={onBackToLobby}>
              Go to Home
            </Button>
          }
        />
      )}

      {!loading && !error && items.length > 0 && (
        <ul className="space-y-2.5">
          {items.map((item) => (
            <li key={`${item.kind}-${item.id}`}>
              <Card className="flex flex-wrap items-center justify-between gap-3 py-4">
                <div className="space-y-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <Badge tone={KIND_TONE[item.kind]}>
                      {KIND_LABEL[item.kind]}
                    </Badge>
                    <span
                      className="text-sm font-semibold"
                      style={{ color: "var(--rz-ink)" }}
                    >
                      {item.title}
                    </span>
                    <Badge tone="neutral">{item.status.replace("_", " ")}</Badge>
                    {item.passed !== null && (
                      <Badge tone={item.passed ? "success" : "warning"}>
                        {mLabel(item.passed)}
                      </Badge>
                    )}
                  </div>
                  <p
                    className="text-xs"
                    style={{
                      color: "var(--rz-text-muted)",
                      fontFamily: "var(--rz-font-mono)",
                    }}
                  >
                    {formatDateTimeInZone(item.started_at, timeZone)}
                    {item.duration_seconds
                      ? ` · ${formatDurationSeconds(item.duration_seconds)}`
                      : ""}
                    {item.score !== null && item.max_score !== null
                      ? ` · ${item.score} / ${item.max_score} pts`
                      : ""}
                  </p>
                </div>

                {item.link && (
                  <Button
                    variant="secondary"
                    size="sm"
                    disabled={loadingId === item.id}
                    onClick={() => void handleOpenItem(item)}
                  >
                    {loadingId === item.id
                      ? "Loading..."
                      : item.status === "in_progress"
                        ? "Resume"
                        : "View"}
                  </Button>
                )}
              </Card>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

function mLabel(passed: boolean): string {
  return passed ? "Estimated pass" : "Below threshold";
}
