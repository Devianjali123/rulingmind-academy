"use client";

import Link from "next/link";

import { linkButton, Pending, primaryLink } from "@/components/admin/cms";
import { Badge, EmptyState, PageTitle, Panel } from "@/components/admin/ui";
import { formatDateTime } from "@/lib/admin/api";
import { KIND_LABEL, useAdminData } from "@/lib/admin/cms";
import type { ReviewRow } from "@/lib/admin/release";
import { areaUrl, type AreaReviewRow } from "@/lib/admin/site";
import { useAdminSession } from "@/lib/admin/session";

type Waiting = Pick<ReviewRow, "title" | "reviewState" | "submittedAt" | "submittedBy" | "note" | "comment" | "ownChanges"> & {
  key: string;
  about: string;
  href: string;
  /** Pages only: visible sections with draft wording. */
  unapprovedCount?: number;
};

const ofPage = (page: ReviewRow): Waiting => ({
  ...page,
  key: `page-${page.id}`,
  about: `${KIND_LABEL[page.kind]} at ${page.path}`,
  href: `/admin/pages/${page.id}/review`,
});
const ofArea = (area: AreaReviewRow): Waiting => ({ ...area, about: "Used on every page", href: areaUrl(area.key) });

/** Every page and site-wide area waiting for review, oldest first, and those that were sent back. */
export function ReviewModule() {
  const { data, error } = useAdminData<{ results: ReviewRow[]; areas: AreaReviewRow[] }>("cms/reviews");
  const { session } = useAdminSession();
  if (!data) return <Pending error={error} label="Loading reviews…" />;
  const rows = [...data.results.map(ofPage), ...data.areas.map(ofArea)].sort((a, b) => (a.submittedAt ?? "").localeCompare(b.submittedAt ?? ""));
  const waiting = rows.filter((row) => row.reviewState === "in_review");
  const returned = rows.filter((row) => row.reviewState === "changes_requested");
  const mayPublish = session.state === "authenticated" && session.user.permissions.publishContent;
  return (
    <>
      <PageTitle title="Review" description="Pages, menus and site settings that were submitted for review. Each one is reviewed on its own." />
      <Panel title="Waiting for review" description="Oldest first.">
        {waiting.length ? (
          <ul className="divide-y divide-line">
            {waiting.map((row) => (
              <Line
                key={row.key}
                row={row}
                action={mayPublish && !row.ownChanges ? "Review" : "Compare"}
                primary={mayPublish && !row.ownChanges}
                who={mayPublish ? (row.ownChanges ? "Waiting for another person" : "You can review") : undefined}
              />
            ))}
          </ul>
        ) : (
          <EmptyState title="Nothing is waiting for review">A page appears here after “Submit for review”.</EmptyState>
        )}
      </Panel>
      <Panel title="Sent back for changes">
        {returned.length ? (
          <ul className="divide-y divide-line">
            {returned.map((row) => (
              <Line key={row.key} row={row} action="Open" />
            ))}
          </ul>
        ) : (
          <EmptyState title="Nothing was sent back" />
        )}
      </Panel>
    </>
  );
}

function Line({ row, action, primary, who }: { row: Waiting; action: string; primary?: boolean; who?: string }) {
  return (
    <li className="flex flex-wrap items-center justify-between gap-x-6 gap-y-3 py-4 first:pt-0 last:pb-0">
      <div className="min-w-0 flex-1 basis-72 text-sm text-slate-text">
        <p className="font-semibold text-navy">{row.title}</p>
        <p className="text-xs break-all">{row.about}</p>
        {row.submittedAt && (
          <p className="mt-1.5 break-words">
            Submitted {formatDateTime(row.submittedAt)}
            {row.submittedBy && ` by ${row.submittedBy}`}
          </p>
        )}
        {row.note && <p className="mt-1 break-words text-navy">Note: {row.note}</p>}
        {row.reviewState === "changes_requested" && row.comment && <p className="mt-1 break-words text-navy">Requested: {row.comment}</p>}
      </div>
      <div className="flex flex-wrap items-center gap-3">
        {who && <Badge tone={row.ownChanges ? "slate" : "green"}>{who}</Badge>}
        {row.unapprovedCount !== undefined && (
          <Badge tone={row.unapprovedCount ? "gold" : "green"}>
            {row.unapprovedCount ? `${row.unapprovedCount} with draft wording` : "All wording approved"}
          </Badge>
        )}
        <Link href={row.href} className={primary ? primaryLink : linkButton}>
          <span>
            {action}
            <span className="sr-only"> {row.title}</span>
          </span>
        </Link>
      </div>
    </li>
  );
}
