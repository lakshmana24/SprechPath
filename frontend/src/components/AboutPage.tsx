import type { PublicExamProfile } from "../lib/ws";
import { Badge, Card, PageHeader, type BadgeTone } from "./ui";

export function AboutPage({
  profile = null,
  onNavigate,
}: {
  profile?: PublicExamProfile | null;
  onNavigate?: (path: string) => void;
}) {
  const profileModules = profile
    ? Object.entries(profile.modules).filter(([, spec]) => spec.enabled)
    : [];
  const disclaimer =
    profile?.disclaimer_text ||
    profile?.non_affiliation_notice ||
    "Practice estimate only, not an official result. Rumzhi is not affiliated with, endorsed by, or connected to any official exam provider.";
  const toneForType = (t?: string | null): BadgeTone => {
    if (
      t === "reading" ||
      t === "listening" ||
      t === "writing" ||
      t === "speaking"
    ) {
      return t;
    }
    return "brand";
  };

  return (
    <div className="rz-enter space-y-6">
      <PageHeader
        badge="About"
        badgeTone="brand"
        title="Rumzhi"
        description="For exams and everyday — a practice platform for language exams and everyday language use across multiple exam profiles."
        actions={<Badge tone="sprechen">Built for RAMYA with love ❤️</Badge>}
      />

      <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
        <Card accent="mock" className="space-y-2">
          <h2 className="text-base font-bold" style={{ color: "var(--rz-ink)" }}>
            How each module works
          </h2>
          <ul
            className="space-y-1.5 text-sm"
            style={{ color: "var(--rz-text-secondary)" }}
          >
            {profileModules.length > 0 ? (
              profileModules.map(([key, spec]) => (
                <li key={key}>
                  <Badge tone={toneForType(spec.type)} className="mr-1.5">
                    {spec.display_name || spec.label}
                  </Badge>
                  {spec.description ||
                    `${spec.parts} parts · ${spec.timer_minutes} min · /${spec.max_scaled} pts.`}
                </li>
              ))
            ) : (
              <>
                <li>
                  <Badge tone="reading" className="mr-1.5">
                    Reading
                  </Badge>
                  Timed or untimed reading tasks defined by the active exam profile.
                </li>
                <li>
                  <Badge tone="listening" className="mr-1.5">
                    Listening
                  </Badge>
                  Listening clips with authentic play limits in exam and mock modes.
                </li>
                <li>
                  <Badge tone="writing" className="mr-1.5">
                    Writing
                  </Badge>
                  Short writing tasks with word-count, register, and rubric feedback.
                </li>
                <li>
                  <Badge tone="speaking" className="mr-1.5">
                    Speaking
                  </Badge>
                  Paired speaking practice with live transcript and typed fallback.
                </li>
              </>
            )}
          </ul>
        </Card>

        <Card accent="warning" className="space-y-2">
          <h2 className="text-base font-bold" style={{ color: "var(--rz-ink)" }}>
            Scoring, estimates &amp; notices
          </h2>
          <p className="text-sm" style={{ color: "var(--rz-text-secondary)" }}>
            Objective modules are scored deterministically against approved answer keys.
            Open-ended writing and speaking feedback uses AI rubric estimates.{" "}
            <strong>Pronunciation is not assessed in this version.</strong>
          </p>
          <p className="text-xs" style={{ color: "var(--rz-text-muted)" }}>
            {disclaimer}
            {profile?.provider_name
              ? ` Provider: ${profile.provider_name}.`
              : ""}
          </p>
          <div className="flex flex-wrap gap-3 pt-1 text-xs font-semibold">
            <a
              href="/privacy"
              onClick={(e) => {
                if (onNavigate) {
                  e.preventDefault();
                  onNavigate("/privacy");
                }
              }}
              className="underline underline-offset-2"
              style={{ color: "var(--rz-brand-text)" }}
            >
              Privacy
            </a>
            <a
              href="/terms"
              onClick={(e) => {
                if (onNavigate) {
                  e.preventDefault();
                  onNavigate("/terms");
                }
              }}
              className="underline underline-offset-2"
              style={{ color: "var(--rz-brand-text)" }}
            >
              Terms
            </a>
          </div>
        </Card>
      </div>

      <Card className="space-y-2">
        <h2 className="text-base font-bold" style={{ color: "var(--rz-ink)" }}>
          Developer
        </h2>
        <p className="text-sm" style={{ color: "var(--rz-text-secondary)" }}>
          Built by Lakshmana Kannan
        </p>
        <div className="flex flex-wrap gap-4 text-xs font-semibold">
          <a
            href="https://github.com/lakshmana24"
            target="_blank"
            rel="noreferrer"
            className="underline underline-offset-2"
            style={{ color: "var(--rz-brand-text)" }}
          >
            GitHub
          </a>
          <a
            href="https://www.linkedin.com/in/lakshmanakannank"
            target="_blank"
            rel="noreferrer"
            className="underline underline-offset-2"
            style={{ color: "var(--rz-brand-text)" }}
          >
            LinkedIn
          </a>
        </div>
      </Card>
    </div>
  );
}
