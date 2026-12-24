import { Card, EmptyState, PageHeader } from "./ui";

export function CommunityPage() {
  return (
    <div className="rz-enter space-y-6">
      <PageHeader
        badge="Coming soon"
        badgeTone="neutral"
        title="Community"
        description="A future space for practising with other adult learners."
      />

      <Card>
        <EmptyState
          title="Not available yet"
          description="Planned features focus on structured peer speaking practice and shared study sessions. There is no sign-up list, backend service, or data collection for this page."
        />
      </Card>
    </div>
  );
}
