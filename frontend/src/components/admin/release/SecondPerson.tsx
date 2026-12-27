import { Alert } from "@/components/admin/ui";

/** What the server says about publishing for the person signed in. */
export type Approval = { inReview: boolean; ownChanges: boolean };

/** Why this person cannot publish now (two-person rule), or null. */
export function secondPersonReason(approval: Approval | undefined): string | null {
  if (!approval) return null;
  if (approval.ownChanges) {
    return "You made changes to this, so another Publisher or Super Admin must approve and publish it.";
  }
  if (!approval.inReview) return "Submit this for review first. Another Publisher or Super Admin then approves and publishes it.";
  return null;
}

/** Two-person rule: whoever changed something never publishes it themselves. */
export function SecondPerson({ approval }: { approval: Approval | undefined }) {
  const reason = secondPersonReason(approval);
  if (!reason) return null;
  return (
    <Alert tone="info" title="A second person approves this">
      {reason}
    </Alert>
  );
}
