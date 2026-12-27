"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import { AuditTable } from "@/components/admin/modules/AuditTable";
import { WebsiteOverview } from "@/components/admin/modules/WebsiteOverview";
import { DashboardSummary } from "@/components/admin/reports/DashboardSummary";
import { Alert, Badge, PageTitle, Panel, Spinner } from "@/components/admin/ui";
import { adminApi, AdminApiError, displayName, formatDateTime, type Dashboard } from "@/lib/admin/api";

/** Real data only: the website's pages, summaries from the reports (as the role allows), this account,
 * recent activity and (Super Admin) account counts. */
export function DashboardModule() {
  const [data, setData] = useState<Dashboard | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let alive = true;
    adminApi<Dashboard>("dashboard")
      .then((value) => alive && setData(value))
      .catch((err) => alive && setError(err instanceof AdminApiError ? err.message : "Could not load the dashboard."));
    return () => {
      alive = false;
    };
  }, []);

  if (error) return <Alert tone="error">{error}</Alert>;
  if (!data) {
    return (
      <p role="status" className="flex items-center gap-2 text-sm text-slate-text">
        <Spinner /> Loading dashboard…
      </p>
    );
  }

  const { account } = data;
  return (
    <>
      <PageTitle
        title={`Welcome, ${account.firstName || displayName(account)}`}
        description={
          account.permissions.viewCms
            ? "The website's pages, a summary of what has been entered, your account and recent activity."
            : "Your account and recent Admin Console activity."
        }
      />

      {account.permissions.viewCms && <WebsiteOverview />}

      <DashboardSummary user={account} />

      <div className="admin-stagger grid gap-4 md:grid-cols-3">
        <Stat label="Your role" value={account.role?.name ?? "—"} />
        <Stat
          label="Multi-factor authentication"
          value={account.mfaEnabled ? "On" : "Off"}
          note={
            account.mfaEnabled
              ? `${account.recoveryCodesRemaining} recovery code${account.recoveryCodesRemaining === 1 ? "" : "s"} left`
              : account.mfaRequired
                ? "Required for your role"
                : "Optional for your role"
          }
          tone={account.mfaEnabled ? "green" : "gold"}
        />
        <Stat
          label="Previous sign-in"
          value={account.previousLogin ? formatDateTime(account.previousLogin) : "This is your first sign-in"}
        />
      </div>

      {account.mfaEnabled && account.recoveryCodesRemaining <= 3 && (
        <Alert tone="info" title="You are running low on recovery codes.">
          Create a new set in{" "}
          <Link href="/admin/account" className="font-semibold underline">
            My account
          </Link>
          .
        </Alert>
      )}

      {data.adminAccounts && (
        <Panel
          title="Admin accounts"
          description="Staff accounts that can use the Admin Console."
          actions={
            <Link href="/admin/users" className="text-sm font-semibold text-blue-bright hover:underline">
              Manage users
            </Link>
          }
        >
          <dl className="grid grid-cols-2 gap-4 sm:grid-cols-4 lg:grid-cols-7">
            <Count label="Active" value={data.adminAccounts.active} />
            <Count label="Inactive" value={data.adminAccounts.inactive} />
            {Object.entries(data.adminAccounts.byRole).map(([role, count]) => (
              <Count key={role} label={role} value={count} />
            ))}
          </dl>
        </Panel>
      )}

      <Panel
        title="Recent activity"
        description={data.activityScope === "all" ? "Latest events across all admin accounts." : "Your latest events."}
        actions={
          <Link href="/admin/audit" className="text-sm font-semibold text-blue-bright hover:underline">
            Open audit log
          </Link>
        }
      >
        <AuditTable events={data.recentActivity} emptyTitle="No activity recorded yet" />
      </Panel>
    </>
  );
}

function Stat({ label, value, note, tone }: { label: string; value: string; note?: string; tone?: "green" | "gold" }) {
  return (
    <div className="admin-panel card-premium rounded-[var(--radius-card)] border border-line bg-white p-5 shadow-soft">
      <p className="text-xs font-semibold tracking-wide text-slate-text uppercase">{label}</p>
      <p className="mt-2 text-lg font-bold text-navy">{tone ? <Badge tone={tone}>{value}</Badge> : value}</p>
      {note && <p className="mt-1 text-sm text-slate-text">{note}</p>}
    </div>
  );
}

function Count({ label, value }: { label: string; value: number }) {
  return (
    <div>
      <dt className="text-xs font-semibold text-slate-text">{label}</dt>
      <dd className="mt-1 font-display text-2xl font-semibold text-navy">{value}</dd>
    </div>
  );
}
