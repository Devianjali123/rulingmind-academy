"use client";

import Link from "next/link";
import type { ReactNode } from "react";

import { AdminButton, Alert, EmptyState, PageTitle, Panel, Spinner } from "@/components/admin/ui";
import {
  REPORT_GROUPS,
  useReportApi,
  type Loaded,
  type ReportKey,
  type ReportListItem,
} from "@/lib/admin/reports";
import { cn } from "@/lib/cn";

import { ACADEMIC_SCREENS, AcademicLinks } from "./AcademicReports";
import { ACTIVITY_SCREENS } from "./ActivityReports";
import { ExportBar } from "./ExportTools";
import { TESTIMONIAL_SCREENS } from "./TestimonialReports";

/** Every report's screen: R1–R4 (academic), R5–R7 (publishing, media, activity) and R9 (testimonials). */
const SCREENS: Partial<Record<ReportKey, () => React.JSX.Element>> = {
  ...ACADEMIC_SCREENS,
  ...ACTIVITY_SCREENS,
  ...TESTIMONIAL_SCREENS,
};

type ListAnswer = { results: ReportListItem[] };

/** The reports this person's role may open, grouped. The server decides the list. */
export function ReportsModule() {
  const state = useReportApi<ListAnswer>("reports");
  return (
    <>
      <PageTitle
        title="Reports"
        description="Summaries of what has been entered and done in the Admin Console. Reports only read: opening one never changes anything."
      />
      <ListStates state={state}>
        {(reports) => {
          const groups = REPORT_GROUPS.map((group) => ({
            ...group,
            items: group.keys
              .map((key) => reports.find((report) => report.key === key))
              .filter((report): report is ReportListItem => !!report),
          })).filter((group) => group.items.length > 0);
          if (groups.length === 0) {
            return (
              <EmptyState title="No report is available for your role">
                Ask a Super Admin if you need access.
              </EmptyState>
            );
          }
          return (
            <>
              {groups.map((group) => (
                <Panel key={group.label} title={group.label} description={group.description}>
                  <ul className="grid gap-3 md:grid-cols-2">
                    {group.items.map((report) => (
                      <li key={report.key}>
                        <ReportCard report={report} />
                      </li>
                    ))}
                  </ul>
                </Panel>
              ))}
              <p className="text-sm text-slate-text">
                A report on enquiries will be added when that part of the Admin Console is built and approved.
              </p>
            </>
          );
        }}
      </ListStates>
    </>
  );
}

function ReportCard({ report }: { report: ReportListItem }) {
  return (
    <Link
      href={`/admin/reports/${report.key}`}
      className={cn(
        "flex h-full flex-col rounded-xl border border-line bg-white p-4 hover:border-navy/35",
        "focus-visible:ring-4 focus-visible:ring-blue-bright/25 focus-visible:outline-none",
      )}
    >
      <span className="text-sm font-semibold text-navy">{report.title}</span>
      <span className="mt-1 flex-1 text-sm leading-relaxed text-slate-text">{report.description}</span>
    </Link>
  );
}

function ListStates({ state, children }: { state: Loaded<ListAnswer>; children: (list: ReportListItem[]) => ReactNode }) {
  if (state.data) return <>{children(state.data.results)}</>;
  if (state.error?.status === 403) {
    return (
      <EmptyState title="Your role cannot open reports">Ask a Super Admin if you need access.</EmptyState>
    );
  }
  if (state.error) {
    return (
      <div className="flex flex-col items-start gap-3">
        <Alert tone="error" title="The list of reports could not be loaded.">
          {state.error.message}
        </Alert>
        <AdminButton tone="outline" onClick={state.reload}>
          Try again
        </AdminButton>
      </div>
    );
  }
  return (
    <p role="status" className="flex items-center gap-2 text-sm text-slate-text">
      <Spinner /> Loading reports…
    </p>
  );
}

/**
 * One report's screen: the academic reports (R1–R4) and the publishing, media
 * and admin activity reports (R5–R7). The server decides who may open each one.
 */
export function ReportScreen({ reportKey }: { reportKey: string }) {
  const state = useReportApi<ListAnswer>("reports");
  return (
    <>
      <Link href="/admin/reports" className="text-sm font-semibold text-blue-bright hover:underline">
        ← All reports
      </Link>
      <ListStates state={state}>
        {(reports) => {
          const report = reports.find((item) => item.key === reportKey);
          if (!report) {
            const known = REPORT_GROUPS.some((group) => (group.keys as string[]).includes(reportKey));
            return known ? (
              <EmptyState title="Your role cannot open this report">
                Ask a Super Admin if you need access.
              </EmptyState>
            ) : (
              <EmptyState title="This report does not exist">Choose a report from the list.</EmptyState>
            );
          }
          const Screen = SCREENS[report.key];
          return (
            <>
              <PageTitle title={report.title} description={report.description} />
              {report.key in ACADEMIC_SCREENS && <AcademicLinks current={report.key} />}
              <ExportBar reportKey={report.key} />
              {Screen ? <Screen /> : <EmptyState title="This report has no screen yet" />}
            </>
          );
        }}
      </ListStates>
    </>
  );
}
