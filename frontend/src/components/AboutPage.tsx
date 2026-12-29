import { Badge, Card, PageHeader } from "./ui";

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

export function AboutPage() {
  return (
    <div className="rz-enter space-y-6">
      <PageHeader
        badge="About"
        badgeTone="brand"
        title="Rumzhi"
        description="For exams and everyday — structured practice across reading, listening, writing, and speaking."
      />

      <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
        <Card accent="mock" className="space-y-2">
          <h2 className="text-base font-bold" style={{ color: "var(--rz-ink)" }}>
            How each module works
          </h2>
          <ul className="space-y-1.5 text-sm" style={{ color: "var(--rz-text-secondary)" }}>
            <li>
              <Badge tone="lesen" className="mr-1.5">Lesen</Badge>
              Timed or untimed reading across articles, notices, emails, and ad matching.
            </li>
            <li>
              <Badge tone="hoeren" className="mr-1.5">Hören</Badge>
              Listening clips with authentic play limits in exam and mock modes.
            </li>
            <li>
              <Badge tone="schreiben" className="mr-1.5">Schreiben</Badge>
              Short SMS and email tasks with word-count, register, and rubric feedback.
            </li>
            <li>
              <Badge tone="sprechen" className="mr-1.5">Sprechen</Badge>
              Paired Examiner and Partner speaking with live transcript and typed fallback.
            </li>
          </ul>
        </Card>

        <Card accent="warning" className="space-y-2">
          <h2 className="text-base font-bold" style={{ color: "var(--rz-ink)" }}>
            Scoring, estimates &amp; notices
          </h2>
          <p className="text-sm" style={{ color: "var(--rz-text-secondary)" }}>
            Lesen and Hören are scored deterministically against approved answer keys.
            Schreiben and Sprechen feedback uses AI rubric estimates.{" "}
            <strong>Pronunciation is not assessed in this version.</strong>
          </p>
          <p className="text-xs" style={{ color: "var(--rz-text-muted)" }}>
            Practice estimate only, not an official result. Rumzhi is not affiliated
            with, endorsed by, or connected to the Goethe-Institut or telc.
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
              <li>Display name (from your invite session)</li>
              <li>Written answers, scores, and mistake-bank entries</li>
              <li>Text transcripts and feedback reports for speaking sessions</li>
              <li>Browser preferences (theme and selected exam profile)</li>
            </ul>
          </div>
          <div>
            <p className="font-semibold" style={{ color: "var(--rz-ink)" }}>
              What is not stored
            </p>
            <ul className="mt-1 list-disc space-y-1 pl-5 text-xs">
              <li>Raw microphone audio recordings are never saved in the database</li>
              <li>No third-party analytics, ads, or social tracking cookies</li>
              <li>No passwords, email addresses, or billing information</li>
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
