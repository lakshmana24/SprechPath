// Draft for owner review — minimal M33 route targets expanded in M34.
import { Button, Card, PageHeader, ThemeToggle } from "./ui";

export function PreferencesPage({ onBack }: { onBack: () => void }) {
  return (
    <div className="rz-enter mx-auto max-w-2xl space-y-6">
      <PageHeader
        badge="Preferences"
        title="Preferences"
        description="Choose how Rumzhi looks on this device."
        actions={
          <Button variant="secondary" size="sm" onClick={onBack}>
            Back to Home
          </Button>
        }
      />
      <Card className="space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <p className="text-sm font-semibold" style={{ color: "var(--rz-ink)" }}>
              Theme
            </p>
            <p className="text-xs" style={{ color: "var(--rz-text-muted)" }}>
              Switch between light and dark appearance.
            </p>
          </div>
          <ThemeToggle />
        </div>
      </Card>
    </div>
  );
}

export function ProfileStubPage({
  displayName,
  onBack,
  onOpenCatalog,
}: {
  displayName: string;
  onBack: () => void;
  onOpenCatalog: () => void;
}) {
  return (
    <div className="rz-enter mx-auto max-w-2xl space-y-6">
      <PageHeader
        badge="Profile"
        title={displayName}
        description="Manage your account details and enrolled exam profiles."
        actions={
          <Button variant="secondary" size="sm" onClick={onBack}>
            Back to Home
          </Button>
        }
      />
      <Card className="space-y-3">
        <p className="text-sm" style={{ color: "var(--rz-text-secondary)" }}>
          Full profile editing arrives in the next update. You can manage your
          active exam from the catalog now.
        </p>
        <div>
          <Button variant="primary" size="sm" onClick={onOpenCatalog}>
            Browse exam catalog
          </Button>
        </div>
      </Card>
    </div>
  );
}

export function PrivacyStubPage({ onBack }: { onBack: () => void }) {
  return (
    <div className="rz-enter mx-auto max-w-3xl space-y-6">
      <PageHeader
        badge="Privacy"
        title="Privacy Notice"
        description="What Rumzhi stores and what it does not store."
        actions={
          <Button variant="secondary" size="sm" onClick={onBack}>
            Back
          </Button>
        }
      />
      <Card>
        <div className="space-y-3 text-sm" style={{ color: "var(--rz-text-secondary)" }}>
          <p>
            <strong style={{ color: "var(--rz-ink)" }}>Stored:</strong> username,
            display name, avatar choice, timezone, hashed password, answers and
            scores, speaking transcripts and feedback, and preferences.
          </p>
          <p>
            <strong style={{ color: "var(--rz-ink)" }}>Not stored:</strong> raw
            audio recordings, email addresses, third-party analytics, or ads.
          </p>
        </div>
      </Card>
    </div>
  );
}

export function LicencesStubPage({ onBack }: { onBack: () => void }) {
  return (
    <div className="rz-enter mx-auto max-w-3xl space-y-6">
      <PageHeader
        badge="Licences"
        title="Open-Source Licences"
        description="Software components powering Rumzhi."
        actions={
          <Button variant="secondary" size="sm" onClick={onBack}>
            Back
          </Button>
        }
      />
      <Card>
        <div className="space-y-2 text-sm" style={{ color: "var(--rz-text-secondary)" }}>
          <p>
            Full open-source component listing is moving here from About in the
            next update.
          </p>
        </div>
      </Card>
    </div>
  );
}
