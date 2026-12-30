import type { PublicExamProfile } from "../lib/ws";
import { Badge, Card, PageHeader, type BadgeTone } from "./ui";

const OSS_COMPONENTS = [
  { name: "React & React DOM", licence: "MIT", role: "Frontend UI" },
  { name: "Radix UI Primitives & Fontsource", licence: "MIT / OFL-1.1", role: "Accessible UI primitives & self-hosted wordmark fonts" },
  { name: "Vite & TypeScript", licence: "MIT / Apache-2.0", role: "Build & types" },
  { name: "Tailwind CSS", licence: "MIT", role: "Utility styling" },
  { name: "Vitest & Playwright & Axe", licence: "MIT / Apache-2.0 / MPL-2.0", role: "Testing & accessibility" },
  { name: "@ricky0123/vad-web & ONNX Runtime Web", licence: "ISC / MIT", role: "In-browser voice activity detection" },
  { name: "FastAPI, Uvicorn & Pydantic", licence: "MIT", role: "Backend API & validation" },
  { name: "SQLAlchemy & Alembic", licence: "MIT", role: "SQLite persistence & migrations" },
  { name: "Piper TTS", licence: "MIT", role: "Optional local speech synthesis" },
];

export function AboutPage({ profile = null }: { profile?: PublicExamProfile | null }) {
  const profileModules = profile
    ? Object.entries(profile.modules).filter(([, spec]) => spec.enabled)
    : [];
  const disclaimer =
    profile?.disclaimer_text ||
    profile?.non_affiliation_notice ||
    "Practice estimate only, not an official result. Rumzhi is not affiliated with, endorsed by, or connected to any official exam provider.";
  const toneForType = (t?: string | null): BadgeTone => {
    if (t === "reading" || t === "listening" || t === "writing" || t === "speaking") {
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
        description="For exams and everyday — structured practice across reading, listening, writing, and speaking modules."
      />

      <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
        <Card accent="mock" className="space-y-2">
          <h2 className="text-base font-bold" style={{ color: "var(--rz-ink)" }}>
            How each module works
          </h2>
          <ul className="space-y-1.5 text-sm" style={{ color: "var(--rz-text-secondary)" }}>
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
                  <Badge tone="reading" className="mr-1.5">Reading</Badge>
                  Timed or untimed reading tasks defined by the active exam profile.
                </li>
                <li>
                  <Badge tone="listening" className="mr-1.5">Listening</Badge>
                  Listening clips with authentic play limits in exam and mock modes.
                </li>
                <li>
                  <Badge tone="writing" className="mr-1.5">Writing</Badge>
                  Short writing tasks with word-count, register, and rubric feedback.
                </li>
                <li>
                  <Badge tone="speaking" className="mr-1.5">Speaking</Badge>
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
          <p className="text-xs font-semibold" style={{ color: "var(--rz-text-secondary)" }}>
            Adults (18+) only. By using this application you confirm you are 18 years
            of age or older.
          </p>
        </Card>
      </div>

      <Card className="space-y-2">
        <h2 className="text-base font-bold" style={{ color: "var(--rz-ink)" }}>
          Privacy summary
        </h2>
        <div className="grid grid-cols-1 gap-4 text-sm sm:grid-cols-2" style={{ color: "var(--rz-text-secondary)" }}>
          <div>
            <p className="font-semibold" style={{ color: "var(--rz-ink)" }}>
              What is stored
            </p>
            <ul className="mt-1 list-disc space-y-1 pl-5 text-xs">
              <li>Username, display name, avatar choice, and saved timezone</li>
              <li>Argon2id-hashed password (never plain text)</li>
              <li>Written answers, scores, and mistake-bank entries</li>
              <li>Text transcripts and feedback reports for speaking sessions</li>
              <li>Preferences (theme and enrolled exam profiles)</li>
            </ul>
          </div>
          <div>
            <p className="font-semibold" style={{ color: "var(--rz-ink)" }}>
              What is not stored
            </p>
            <ul className="mt-1 list-disc space-y-1 pl-5 text-xs">
              <li>Raw microphone audio recordings are never stored</li>
              <li>No email addresses or billing information</li>
              <li>No third-party analytics, ads, or social tracking cookies</li>
            </ul>
          </div>
        </div>
      </Card>

      <Card className="space-y-3">
        <h2 className="text-base font-bold" style={{ color: "var(--rz-ink)" }}>
          Open-source components
        </h2>
        <ul className="grid grid-cols-1 gap-2 sm:grid-cols-2">
          {OSS_COMPONENTS.map((comp) => (
            <li
              key={comp.name}
              className="flex items-center justify-between gap-2 rounded-lg border px-3 py-2 text-xs"
              style={{
                backgroundColor: "var(--rz-surface-subtle)",
                borderColor: "var(--rz-border)",
              }}
            >
              <div>
                <p className="font-semibold" style={{ color: "var(--rz-ink)" }}>
                  {comp.name}
                </p>
                <p style={{ color: "var(--rz-text-muted)" }}>{comp.role}</p>
              </div>
              <Badge tone="neutral">{comp.licence}</Badge>
            </li>
          ))}
        </ul>
      </Card>
    </div>
  );
}
