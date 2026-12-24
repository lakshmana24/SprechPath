import { Card, EmptyState, PageHeader } from "./ui";

export function SimulationsPage() {
  return (
    <div className="rz-enter space-y-6">
      <PageHeader
        badge="Simulations"
        badgeTone="sim"
        title="Everyday Speaking Simulations"
        description="Ungraded real-life speaking scenarios with an AI persona, clear goals, optional hint phrases, and plain-language feedback."
      />

      <Card>
        <EmptyState
          title="Scenario catalog arrives next"
          description="Real-life scenarios covering housing, university, daily errands, health, travel, and work are planned for this section. No scores or pass/fail labels are assigned during simulations."
        />
      </Card>
    </div>
  );
}
