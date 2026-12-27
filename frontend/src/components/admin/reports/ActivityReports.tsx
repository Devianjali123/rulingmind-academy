"use client";

import Link from "next/link";

import { Alert, Badge, EmptyState, Panel } from "@/components/admin/ui";
import { formatDateTime } from "@/lib/admin/api";
import { KIND_LABEL } from "@/lib/admin/cms";
import {
  formatBytes,
  MEDIA_STATE_LABELS,
  OUTCOME_LABELS,
  PAGE_STATE_LABELS,
  useReportApi,
  type ActivityFull,
  type MediaFull,
  type PageState,
  type PublishingFull,
  type ReportKey,
} from "@/lib/admin/reports";
import { useAdminSession } from "@/lib/admin/session";

import { CountChart, FilterBar, Figures, ReportStates, StateBadge, Table, useFilters, type FilterName } from "./parts";

/**
 * Reports R5–R7 (Stage R-4): publishing and review, media usage, admin
 * activity. Every figure comes from the server's read-only report; this file
 * only lays it out. There is no button that changes anything.
 */
export const ACTIVITY_SCREENS: Partial<Record<ReportKey, () => React.JSX.Element>> = {
  publishing: PublishingScreen,
  media: MediaScreen,
  "admin-activity": ActivityScreen,
};

const when = (value: string | null) => (value ? formatDateTime(value) : "—");
const plural = (n: number, one: string, many = `${one}s`) => `${n} ${n === 1 ? one : many}`;
const PAGE_STATE_TONE: Record<PageState, string> = {
  published: "entered",
  draft: "not_entered",
  unpublished_changes: "partly",
  in_review: "planned",
  changes_requested: "closed",
};

function States({ states }: { states: PageState[] }) {
  return (
    <span className="flex flex-wrap gap-1.5">
      {states.map((state) => (
        <StateBadge key={state} state={PAGE_STATE_TONE[state]} label={PAGE_STATE_LABELS[state]} />
      ))}
    </span>
  );
}

/* --- R5: publishing and review -------------------------------------------------------- */

function PublishingScreen() {
  const names: FilterName[] = ["period", "class", "kind", "status"];
  const filters = useFilters(names);
  const state = useReportApi<PublishingFull>(`reports/publishing${filters.query ? `?${filters.query}` : ""}`);
  return (
    <>
      <FilterBar
        label="Publishing and review"
        names={names}
        filters={filters}
        statuses={PAGE_STATE_LABELS}
        kinds={KIND_LABEL}
        answer={state.data}
      />
      <ReportStates state={state} label="Loading publishing and review…">
        {(data) => (
          <>
            <Figures
              items={[
                { label: "Pages", value: data.counts.pages, note: filters.active ? "Matching the filters" : "In this console" },
                { label: "Published", value: data.counts.byState.published, note: `${data.counts.byState.unpublished_changes} with unpublished changes` },
                { label: "Waiting for review", value: data.counts.byState.in_review + data.counts.areasByState.in_review, note: "Pages and site settings" },
                { label: "Changes requested", value: data.counts.byState.changes_requested + data.counts.areasByState.changes_requested, note: "Sent back to their authors" },
              ]}
            />
            <Panel title="Waiting for review" description="Oldest first. A second Publisher or Super Admin approves each one (two-person rule).">
              {data.waiting.length === 0 ? (
                <EmptyState title="Nothing is waiting for review" />
              ) : (
                <Table
                  caption="Waiting for review"
                  head={["Title", "Kind", "Sent by", "Sent", "Waiting"]}
                  minWidth="36rem"
                  rows={data.waiting.map((row) => ({
                    key: `${row.type}-${row.id ?? row.key}`,
                    cells: [
                      row.type === "page" ? (
                        <Link key="l" href={`/admin/pages/${row.id}/review`} className="hover:text-blue-bright hover:underline">
                          {row.title}
                        </Link>
                      ) : (
                        row.title
                      ),
                      row.type === "page" ? "Page" : "Site setting",
                      row.submittedBy ?? "—",
                      when(row.submittedAt),
                      row.waitingDays === null ? "—" : row.waitingDays === 0 ? "Less than a day" : plural(row.waitingDays, "day"),
                    ],
                  }))}
                />
              )}
            </Panel>
            <Panel
              title="Review activity"
              description="Counted from the audit log for the period chosen, without names. Who did what is in the Admin activity report."
            >
              <div className="grid gap-4 md:grid-cols-2">
                <CountChart title="Submitted for review" series={data.submitted} />
                <CountChart title="Published" series={data.published} />
              </div>
              <div className="mt-5">
                <Table
                  caption="Review activity by step"
                  head={["Step", "Times", "Refused"]}
                  minWidth="26rem"
                  rows={data.activity.map((row) => ({
                    key: row.action,
                    cells: [row.label, row.count, row.denied || "—"],
                  }))}
                />
              </div>
            </Panel>
            <Panel title="Pages" description="Every page shown, with its current state.">
              {data.pages.length === 0 ? (
                <EmptyState title={filters.active ? "No page matches these filters" : "No page yet"} />
              ) : (
                <Table
                  caption="Pages and their state"
                  head={["Page", "Address", "Type", "State", "Published"]}
                  minWidth="44rem"
                  rows={data.pages.map((page) => ({
                    key: page.id,
                    cells: [
                      <Link key="l" href={`/admin/pages/${page.id}`} className="hover:text-blue-bright hover:underline">
                        {page.title}
                      </Link>,
                      <span key="p" className="break-all">
                        {page.path}
                      </span>,
                      KIND_LABEL[page.kind as keyof typeof KIND_LABEL] ?? page.kind,
                      <States key="s" states={page.states} />,
                      when(page.publishedAt),
                    ],
                  }))}
                />
              )}
            </Panel>
            {!(filters.values.class || filters.values.kind) && (
              <Panel title="Site settings" description="Header, footer, contact details and other site-wide settings.">
                {data.areas.length === 0 ? (
                  <EmptyState title="No site setting matches this status" />
                ) : (
                  <Table
                    caption="Site settings and their state"
                    head={["Setting", "Saved", "State"]}
                    minWidth="28rem"
                    rows={data.areas.map((area) => ({
                      key: area.key,
                      cells: [area.title, area.isSaved ? "Yes" : "Not entered yet", <States key="s" states={area.states} />],
                    }))}
                  />
                )}
              </Panel>
            )}
          </>
        )}
      </ReportStates>
    </>
  );
}

/* --- R6: media usage ---------------------------------------------------------------- */

function MediaScreen() {
  const names: FilterName[] = ["status"];
  const filters = useFilters(names);
  const state = useReportApi<MediaFull>(`reports/media${filters.query ? `?${filters.query}` : ""}`);
  return (
    <>
      <FilterBar label="Media usage" names={names} filters={filters} statuses={MEDIA_STATE_LABELS} answer={state.data} />
      <ReportStates state={state} label="Loading media usage…">
        {(data) => {
          const c = data.counts;
          const nothing = c.total === 0 && c.binned === 0;
          return (
            <>
              <Figures
                items={[
                  { label: "Images and logos", value: c.total, note: `${plural(c.images, "image")}, ${plural(c.logos, "logo")}` },
                  { label: "Not used anywhere", value: c.unused, note: `${c.used} used on pages or settings` },
                  { label: "Missing a description", value: c.missingAlt, note: "Needed by screen readers" },
                  { label: "In the recycle bin", value: c.binned, note: "Never counted as unused" },
                  { label: "Shows people", value: c.showsPeople, note: "Marked when uploaded" },
                  { label: "Space used", value: formatBytes(c.storageBytes), note: "All versions kept" },
                  { label: "Current versions", value: formatBytes(c.currentBytes), note: "The versions in use now" },
                ]}
              />
              <Panel
                title="Images"
                description={
                  data.matching > data.shown
                    ? `The first ${data.shown} of ${data.matching}, newest first.`
                    : "Newest first. “Used” counts pages and site settings that show the image now."
                }
                actions={
                  <Link href="/admin/media" className="text-sm font-semibold text-blue-bright hover:underline">
                    Open the Media library
                  </Link>
                }
              >
                {data.images.length === 0 ? (
                  nothing ? (
                    <EmptyState title="No image has been uploaded yet" />
                  ) : (
                    <EmptyState title="No image matches this status">Change or clear the filter to see more.</EmptyState>
                  )
                ) : (
                  <Table
                    caption="Images and how they are used"
                    head={["Name", "Kind", "Folder", "State", "Used in", "Size", "Uploaded"]}
                    minWidth="50rem"
                    rows={data.images.map((image) => ({
                      key: image.uid,
                      cells: [
                        image.name,
                        image.kind === "logo" ? "Logo" : "Image",
                        image.folder ?? "No folder",
                        <span key="s" className="flex flex-wrap gap-1.5">
                          {image.states.map((s) => (
                            <StateBadge
                              key={s}
                              state={s === "used" ? "entered" : s === "binned" ? "closed" : s === "unused" ? "partly" : "planned"}
                              label={MEDIA_STATE_LABELS[s]}
                            />
                          ))}
                        </span>,
                        image.uses ? plural(image.uses, "place") : "—",
                        <span key="b" className="whitespace-nowrap tabular-nums">
                          {image.bytes === null ? "—" : formatBytes(image.bytes)}
                          {image.width && image.height ? ` · ${image.width}×${image.height}` : ""}
                        </span>,
                        when(image.uploadedAt),
                      ],
                    }))}
                  />
                )}
              </Panel>
            </>
          );
        }}
      </ReportStates>
    </>
  );
}

/* --- R7: admin activity ------------------------------------------------------------- */

function ActivityScreen() {
  const { session } = useAdminSession();
  const everyone = session.state === "authenticated" && session.user.permissions.viewAllAudit;
  // Only a Super Admin may filter by person or role; the server ignores them for anyone else.
  const names: FilterName[] = everyone ? ["period", "status", "actor", "role"] : ["period", "status"];
  const filters = useFilters(names);
  const state = useReportApi<ActivityFull>(`reports/admin-activity${filters.query ? `?${filters.query}` : ""}`);
  return (
    <>
      <FilterBar label="Admin activity" names={names} filters={filters} statuses={OUTCOME_LABELS} answer={state.data} />
      <ReportStates state={state} label="Loading admin activity…">
        {(data) => (
          <>
            <Alert tone="info">
              {data.scope === "all"
                ? "You see everyone's activity, as in the audit log."
                : "You see only your own activity, as in the audit log. A Super Admin sees everyone's."}{" "}
              No IP addresses are recorded or shown.
            </Alert>
            <Figures
              items={[
                { label: "Events", value: data.counts.events, note: "In the period chosen" },
                { label: "Successful", value: data.counts.success },
                { label: "Denied", value: data.counts.denied, note: "Refused by a permission or rule" },
                { label: "Failed", value: data.counts.failure, note: "For example a wrong password" },
              ]}
            />
            <Panel title="Activity over time">
              <CountChart title="Events" series={data.series} />
            </Panel>
            <Panel title="Sign-in and access" description="Events that matter for security, in the period chosen.">
              <dl className="grid grid-cols-2 gap-4 sm:grid-cols-3 lg:grid-cols-5">
                {(
                  [
                    ["Sign-in failures", data.security.signInFailed],
                    ["Lockouts", data.security.lockedOut],
                    ["Code failures (MFA)", data.security.mfaFailed],
                    ["Access refused", data.security.accessDenied],
                    ["Sessions ended", data.security.sessionsEnded],
                  ] as const
                ).map(([label, value]) => (
                  <div key={label}>
                    <dt className="text-xs font-semibold text-slate-text">{label}</dt>
                    <dd className="mt-1 font-display text-2xl font-semibold text-navy tabular-nums">{value}</dd>
                  </div>
                ))}
              </dl>
            </Panel>
            {data.byPerson && (
              <Panel title="By person" description="Admin accounts with activity in the period, most active first.">
                {data.byPerson.length === 0 ? (
                  <EmptyState title="No activity in this period" />
                ) : (
                  <Table
                    caption="Activity by person"
                    head={["Person", "Role", "Events", "Denied", "Last activity"]}
                    minWidth="38rem"
                    rows={data.byPerson.map((p) => ({
                      key: `${p.id}-${p.email}`,
                      cells: [
                        <span key="e" className="break-all">
                          {p.email ?? "No account (system or set-up)"}
                          {p.id !== null && !p.isActive && <span className="ml-2 text-xs font-normal text-slate-text">(inactive)</span>}
                        </span>,
                        p.role ?? "—",
                        p.count,
                        p.denied || "—",
                        when(p.lastAt),
                      ],
                    }))}
                  />
                )}
              </Panel>
            )}
            <Panel
              title="By action"
              actions={
                <Link href="/admin/audit" className="text-sm font-semibold text-blue-bright hover:underline">
                  Open the audit log
                </Link>
              }
            >
              {data.byAction.length === 0 ? (
                <EmptyState title={filters.active ? "No activity matches these filters" : "No activity in this period"} />
              ) : (
                <Table
                  caption="Activity by action"
                  head={["Action", "Times", "Denied", "Failed"]}
                  minWidth="30rem"
                  rows={data.byAction.map((row) => ({
                    key: row.action,
                    cells: [row.label, row.count, row.denied || "—", row.failed || "—"],
                  }))}
                />
              )}
            </Panel>
            <p className="text-sm text-slate-text">
              <Badge tone="slate">Read only</Badge> This report changes nothing and shows no content, only what happened
              and who did it.
            </p>
          </>
        )}
      </ReportStates>
    </>
  );
}
