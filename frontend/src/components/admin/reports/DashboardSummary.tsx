"use client";

import Link from "next/link";
import type { ReactNode } from "react";

import { AdminButton, Alert, Badge, Panel, Spinner } from "@/components/admin/ui";
import type { AdminUser } from "@/lib/admin/api";
import {
  formatBytes,
  OFFER_LABELS,
  useReportApi,
  type BatchesFeesReport,
  type ClassOfferReport,
  type CompletenessReport,
  type Loaded,
  type MediaReport,
  type ProgrammesReport,
} from "@/lib/admin/reports";
import { cn } from "@/lib/cn";

const NOT_ENTERED = "Not entered yet";

/**
 * Dashboard summary cards, from the read-only reports. Each card asks only
 * for what this person's role may see (the server checks again); a card the
 * role cannot see is not shown at all. Nothing is estimated: when nothing has
 * been entered, the card says so instead of showing a zero score.
 */
export function DashboardSummary({ user }: { user: AdminUser }) {
  const academics = user.permissions.viewAcademics;
  const classes = academics && user.permissions.viewCms;
  const media = user.permissions.viewCms;
  if (!academics && !media) return null;
  return (
    <section aria-labelledby="summary-heading" className="flex flex-col gap-4">
      <div className="flex flex-wrap items-end justify-between gap-2">
        <h2 id="summary-heading" className="text-base font-bold text-navy">
          At a glance
        </h2>
        <Link href="/admin/reports" className="text-sm font-semibold text-blue-bright hover:underline">
          All reports
        </Link>
      </div>
      {classes && <ClassesCard />}
      <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
        {academics && <OfferCard />}
        {academics && <CoursesCard />}
        {media && <MediaCard />}
      </div>
    </section>
  );
}

/* --- States shared by every card -------------------------------------------- */

function Card({
  title,
  href,
  linkLabel,
  children,
}: {
  title: string;
  href: string;
  linkLabel: string;
  children: ReactNode;
}) {
  return (
    <div className="flex h-full flex-col rounded-[var(--radius-card)] border border-line bg-white p-5 shadow-soft">
      <h3 className="text-sm font-bold text-navy">{title}</h3>
      <div className="mt-3 flex-1">{children}</div>
      <Link href={href} className="mt-4 text-sm font-semibold text-blue-bright hover:underline">
        {linkLabel}
      </Link>
    </div>
  );
}

function Loading({ label }: { label: string }) {
  return (
    <p role="status" className="flex items-center gap-2 text-sm text-slate-text">
      <Spinner /> {label}
    </p>
  );
}

/** Loading, refused or failed: the card says which, and offers to try again. */
function Waiting<T>({ state, label, children }: { state: Loaded<T>; label: string; children: (data: T) => ReactNode }) {
  if (state.data) return <>{children(state.data)}</>;
  if (state.error?.status === 403) {
    return <p className="text-sm text-slate-text">Your role cannot see this summary.</p>;
  }
  if (state.error) {
    return (
      <div className="flex flex-col items-start gap-2">
        <Alert tone="error">{state.error.message}</Alert>
        <AdminButton tone="outline" onClick={state.reload}>
          Try again
        </AdminButton>
      </div>
    );
  }
  return <Loading label={label} />;
}

function Figures({ rows }: { rows: [string, ReactNode][] }) {
  return (
    <dl className="grid grid-cols-2 gap-x-4 gap-y-3">
      {rows.map(([label, value]) => (
        <div key={label}>
          <dt className="text-xs font-semibold text-slate-text">{label}</dt>
          <dd className="mt-0.5 font-display text-xl font-semibold text-navy tabular-nums">{value}</dd>
        </div>
      ))}
    </dl>
  );
}

/* --- Classes 6–12 ------------------------------------------------------------ */

function ClassesCard() {
  const state = useReportApi<CompletenessReport>("reports/academic-completeness");
  return (
    <Panel
      title="Classes 6–12"
      description="What has been entered for each class. Every class is counted on its own."
      actions={
        <Link
          href="/admin/reports/academic-completeness"
          className="text-sm font-semibold text-blue-bright hover:underline"
        >
          Open report
        </Link>
      }
    >
      <Waiting state={state} label="Loading classes…">
        {(data) => (
          <ul className="grid grid-cols-2 gap-3 sm:grid-cols-4 lg:grid-cols-7">
            {data.classes.map((row) => {
              const { entered, partly, counted, nothingEntered } = row.summary;
              return (
                <li key={row.number}>
                  <Link
                    href={`/admin/reports/academic-completeness?class=${row.number}`}
                    className={cn(
                      "flex h-full flex-col rounded-xl border bg-white p-3 hover:border-navy/35",
                      "focus-visible:ring-4 focus-visible:ring-blue-bright/25 focus-visible:outline-none",
                      nothingEntered ? "border-dashed border-line" : "border-line",
                    )}
                  >
                    <span className="text-sm font-semibold text-navy">Class {row.number}</span>
                    {nothingEntered ? (
                      <span className="mt-1 text-xs text-slate-text">{NOT_ENTERED}</span>
                    ) : (
                      <>
                        <span className="mt-1 text-xs text-slate-text">
                          {entered} of {counted} items entered
                        </span>
                        {partly > 0 && <span className="text-xs text-slate-text">{partly} partly</span>}
                      </>
                    )}
                  </Link>
                </li>
              );
            })}
          </ul>
        )}
      </Waiting>
    </Panel>
  );
}

/* --- Boards and subjects --------------------------------------------------- */

function OfferCard() {
  const state = useReportApi<ClassOfferReport>("reports/class-offer");
  return (
    <Card title="Boards and subjects" href="/admin/reports/class-offer" linkLabel="Open report">
      <Waiting state={state} label="Loading boards and subjects…">
        {(data) =>
          data.boardsEntered === 0 && data.subjectsEntered === 0 ? (
            <p className="text-sm text-slate-text">{NOT_ENTERED}. No board or subject has been added.</p>
          ) : (
            <div className="flex flex-col gap-3">
              <p className="text-sm text-slate-text">
                {data.boardsEntered} {data.boardsEntered === 1 ? "board" : "boards"} and {data.subjectsEntered}{" "}
                {data.subjectsEntered === 1 ? "subject" : "subjects"} added. Each is counted once for every class
                from 6 to 12.
              </p>
              <StatusLine label="Boards in classes" counts={data.totals.boards} />
              <StatusLine label="Subjects in classes" counts={data.totals.subjects} />
            </div>
          )
        }
      </Waiting>
    </Card>
  );
}

function StatusLine({ label, counts }: { label: string; counts: ClassOfferReport["totals"]["boards"] }) {
  const decided = Object.entries(OFFER_LABELS).filter(([key]) => (counts[key as keyof typeof counts] ?? 0) > 0);
  const open = counts.not_entered ?? 0;
  return (
    <div>
      <p className="text-xs font-semibold text-slate-text">{label}</p>
      <p className="mt-1 flex flex-wrap gap-1.5">
        {decided.map(([key, name]) => (
          <Badge key={key} tone={key === "available" ? "green" : key === "not_offered" ? "slate" : "gold"}>
            {name}: {counts[key as keyof typeof counts]}
          </Badge>
        ))}
        {open > 0 && <Badge tone="slate">{NOT_ENTERED}: {open}</Badge>}
      </p>
    </div>
  );
}

/* --- Courses, batches and fees ---------------------------------------------- */

function CoursesCard() {
  const courses = useReportApi<ProgrammesReport>("reports/programmes-courses");
  const batches = useReportApi<BatchesFeesReport>("reports/batches-fees");
  const both: Loaded<[ProgrammesReport, BatchesFeesReport]> = {
    data: courses.data && batches.data ? [courses.data, batches.data] : null,
    error: courses.error ?? batches.error,
    loading: courses.loading || batches.loading,
    reload: () => {
      courses.reload();
      batches.reload();
    },
  };
  const count = (n: number) => (n ? String(n) : <span className="text-sm font-normal text-slate-text">{NOT_ENTERED}</span>);
  return (
    <Card title="Courses, batches and fees" href="/admin/reports/batches-fees" linkLabel="Open report">
      <Waiting state={both} label="Loading courses, batches and fees…">
        {([c, b]) => (
          <Figures
            rows={[
              ["Programmes", count(c.counts.programmes)],
              ["Courses", count(c.counts.courses)],
              ["Batches", b.counts.batches ? `${b.counts.publishedBatches} of ${b.counts.batches} published` : count(0)],
              ["Fees", b.counts.fees ? `${b.counts.approvedFees} of ${b.counts.fees} approved` : count(0)],
            ]}
          />
        )}
      </Waiting>
    </Card>
  );
}

/* --- Media ------------------------------------------------------------------- */

function MediaCard() {
  const state = useReportApi<MediaReport>("reports/media");
  return (
    <Card title="Media library" href="/admin/reports/media" linkLabel="Open report">
      <Waiting state={state} label="Loading media…">
        {({ counts }) =>
          counts.total === 0 && counts.binned === 0 ? (
            <p className="text-sm text-slate-text">No image has been uploaded yet.</p>
          ) : (
            <Figures
              rows={[
                ["Images and logos", counts.total],
                ["Not used anywhere", counts.unused],
                ["Missing a description", counts.missingAlt],
                ["Space used", formatBytes(counts.storageBytes)],
              ]}
            />
          )
        }
      </Waiting>
    </Card>
  );
}
