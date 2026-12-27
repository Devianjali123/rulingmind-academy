"use client";

import Link from "next/link";

import { Pending, StatusBadges } from "@/components/admin/cms";
import { EmptyState, Panel } from "@/components/admin/ui";
import { formatDateTime } from "@/lib/admin/api";
import { useAdminData, type CmsOverview, type PageRow } from "@/lib/admin/cms";
import { cn } from "@/lib/cn";

/** Dashboard: how the website's pages stand right now. */
export function WebsiteOverview() {
  const { data, error } = useAdminData<CmsOverview>("cms/overview");
  if (!data) return <Pending error={error} label="Loading website overview…" />;
  const { counts } = data;

  return (
    <>
      <section aria-labelledby="website-figures">
        <h2 id="website-figures" className="sr-only">
          Website pages
        </h2>
        <ul className="admin-stagger grid grid-cols-2 gap-3 sm:gap-4 xl:grid-cols-4">
          <Figure href="/admin/pages" label="Website pages" value={counts.total} note="In this console" />
          <Figure href="/admin/pages?status=draft" label="Drafts" value={counts.draft} note="Not published yet" />
          <Figure
            href="/admin/pages?status=in_review"
            label="Waiting for review"
            value={counts.inReview}
            note={
              counts.changesRequested ? `${counts.changesRequested} with changes requested` : "Submitted for approval"
            }
            highlight={counts.inReview > 0}
          />
          <Figure
            href="/admin/pages?status=published"
            label="Published"
            value={counts.published}
            note={
              counts.unpublishedChanges
                ? `${counts.unpublishedChanges} with unpublished changes`
                : "Published from this console"
            }
          />
        </ul>
        {counts.total > 0 && (
          <p className="mt-3 text-sm text-slate-text">
            The public website is still shown from its original files. Drafts and pages published here do not affect it yet.
          </p>
        )}
      </section>

      <div className="grid gap-6 xl:grid-cols-2">
        <Panel title="Waiting for review" description="Pages submitted for approval, oldest first.">
          {data.awaitingReview.length ? (
            <PageLines
              pages={data.awaitingReview}
              to="/review"
              detail={(page) => `Submitted ${formatDateTime(page.submittedAt)} by ${page.submittedBy ?? "unknown"}`}
            />
          ) : (
            data.areasInReview === 0 && <EmptyState title="Nothing is waiting for review" />
          )}
          {data.areasInReview > 0 && (
            <p className="mt-3 text-sm text-navy">
              <Link href="/admin/review" className="font-semibold hover:text-blue-bright hover:underline">
                {data.areasInReview === 1 ? "1 menu or site setting" : `${data.areasInReview} menus or site settings`}
              </Link>{" "}
              also waiting.
            </p>
          )}
        </Panel>
        <Panel title="Recently edited" description="The latest pages changed by your team.">
          {data.recentlyEdited.length ? (
            <PageLines
              pages={data.recentlyEdited}
              detail={(page) => `${formatDateTime(page.editedAt)} by ${page.editedBy ?? "unknown"}`}
            />
          ) : (
            <EmptyState title="No page has been edited yet">
              {data.importedAt && `The current website was imported on ${formatDateTime(data.importedAt)}.`}
            </EmptyState>
          )}
        </Panel>
      </div>
    </>
  );
}

function Figure({
  href,
  label,
  value,
  note,
  highlight,
}: {
  href: string;
  label: string;
  value: number;
  note: string;
  highlight?: boolean;
}) {
  return (
    <li>
      <Link
        href={href}
        className={cn(
          "flex h-full flex-col rounded-[var(--radius-card)] border bg-white p-4 shadow-soft hover:border-navy/35 sm:p-5",
          "focus-visible:ring-4 focus-visible:ring-blue-bright/25 focus-visible:outline-none",
          highlight ? "border-gold" : "border-line",
        )}
      >
        <span className="text-sm font-semibold text-navy">{label}</span>
        <span className="mt-1 font-display text-4xl font-semibold text-navy tabular-nums">{value}</span>
        <span className="mt-1 text-xs leading-relaxed text-slate-text sm:text-sm">{note}</span>
      </Link>
    </li>
  );
}

function PageLines<T extends PageRow>({ pages, to = "", detail }: { pages: T[]; to?: "" | "/review"; detail: (page: T) => string }) {
  return (
    <ul className="divide-y divide-line">
      {pages.map((page) => (
        <li
          key={page.id}
          className="flex flex-wrap items-center justify-between gap-x-4 gap-y-1.5 py-3 first:pt-0 last:pb-0"
        >
          <div className="min-w-0">
            <Link
              href={`/admin/pages/${page.id}${to}`}
              className="text-sm font-semibold text-navy hover:text-blue-bright hover:underline"
            >
              {page.title}
            </Link>
            <p className="text-xs break-words text-slate-text">{detail(page)}</p>
          </div>
          <StatusBadges page={page} />
        </li>
      ))}
    </ul>
  );
}
