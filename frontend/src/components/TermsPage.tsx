// Draft for owner review
import { Button, Card, PageHeader } from "./ui";

export function TermsPage({ onBack }: { onBack?: () => void }) {
  return (
    <div className="rz-enter mx-auto max-w-4xl space-y-6">
      <PageHeader
        badge="Terms"
        badgeTone="neutral"
        title="Terms of Use"
        description="Plain-language terms governing access to Rumzhi."
        actions={
          onBack ? (
            <Button variant="secondary" size="sm" onClick={onBack}>
              Back
            </Button>
          ) : undefined
        }
      />

      <Card>
        <div className="space-y-4 text-sm leading-relaxed" style={{ color: "var(--rz-text-secondary)" }}>
        <section className="space-y-1">
          <h2 className="text-base font-bold" style={{ color: "var(--rz-ink)" }}>
            1. Use of the service
          </h2>
          <p>
            Rumzhi is an invite-gated practice platform for language exams and everyday
            language use. You are responsible for keeping your login credentials private
            and for activity under your account.
          </p>
        </section>

        <section className="space-y-1">
          <h2 className="text-base font-bold" style={{ color: "var(--rz-ink)" }}>
            2. Practice estimates only
          </h2>
          <p>
            All scores, feedback reports, and pass indicators produced by Rumzhi are
            unofficial practice estimates. They are not official exam results, and Rumzhi
            is not affiliated with or endorsed by any official exam provider.
          </p>
        </section>

        <section className="space-y-1">
          <h2 className="text-base font-bold" style={{ color: "var(--rz-ink)" }}>
            3. Age requirement (18+)
          </h2>
          <p>
            Adults (18+) only. By creating or using an account, you confirm that you are
            18 years of age or older.
          </p>
        </section>

        <section className="space-y-1">
          <h2 className="text-base font-bold" style={{ color: "var(--rz-ink)" }}>
            4. Acceptable use
          </h2>
          <p>
            Do not attempt to bypass access controls, disrupt the service, share
            registration codes publicly, or submit unlawful, abusive, or harmful content.
          </p>
        </section>

        <section className="space-y-1">
          <h2 className="text-base font-bold" style={{ color: "var(--rz-ink)" }}>
            5. No warranty
          </h2>
          <p>
            Rumzhi is provided as is without warranty of any kind, including accuracy,
            uninterrupted availability, or exam outcomes. Features may change or be
            discontinued at any time.
          </p>
        </section>
        </div>
      </Card>
    </div>
  );
}
