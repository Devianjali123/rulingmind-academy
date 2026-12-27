"use client";

import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { useCallback, useEffect, useRef, useState } from "react";

import { AuthLoading } from "@/components/admin/AuthFrame";
import { AdminButton, Alert, EmptyState, Spinner } from "@/components/admin/ui";
import { adminApi, adminDownload, AdminApiError, formatDateTime } from "@/lib/admin/api";
import { EXPORT_LIMIT, type PrintAnswer } from "@/lib/admin/reports";
import { useAdminSession, useSessionRoute } from "@/lib/admin/session";

import "./print-page.css";

/**
 * Stage R-5: CSV download and the print view of a report. Only a Super Admin
 * or a Publisher sees these controls; the server checks again, applies the
 * report's own rules (everyone's activity only for a Super Admin) and records
 * each export in the audit log: person, report, format, filter names and the
 * number of rows. Nothing else changes.
 */

type Outcome =
  | { state: "idle" }
  | { state: "busy" }
  | { state: "done"; filename: string; rows: number }
  | { state: "failed"; error: AdminApiError };

function problem(error: AdminApiError) {
  if (error.status === 403) return { title: "Your role cannot export this report.", text: "Ask a Super Admin if you need a copy." };
  if (error.code === "too_many_rows") return { title: "This export is too long.", text: error.message };
  return { title: "The export did not work.", text: error.message };
}

/** The export controls above a report (shown only to roles that may export). */
export function ExportBar({ reportKey }: { reportKey: string }) {
  const { session } = useAdminSession();
  const query = useSearchParams().toString();
  const [last, setOutcome] = useState<Outcome & { query?: string }>({ state: "idle" });
  const may = session.state === "authenticated" && session.user.permissions.exportReports;
  // A different filter is a different export: the last message no longer applies.
  const outcome: Outcome = last.state === "busy" || last.query === query ? last : { state: "idle" };

  if (!may) {
    return (
      <p className="text-sm text-slate-text print:hidden">
        Downloads and printing of reports are for a Super Admin or a Publisher.
      </p>
    );
  }

  async function download() {
    setOutcome({ state: "busy" });
    try {
      const file = await adminDownload(`reports/${reportKey}/export/${query ? `?${query}` : ""}`, { format: "csv" });
      const url = URL.createObjectURL(file.blob);
      const link = document.createElement("a");
      link.href = url;
      link.download = file.filename;
      document.body.append(link);
      link.click();
      link.remove();
      window.setTimeout(() => URL.revokeObjectURL(url), 1000);
      setOutcome({ state: "done", filename: file.filename, rows: file.rows, query });
    } catch (error) {
      setOutcome({ state: "failed", error: error instanceof AdminApiError ? error : new AdminApiError(0, null), query });
    }
  }

  const failed = outcome.state === "failed" ? problem(outcome.error) : null;
  return (
    <section aria-label="Export this report" className="space-y-3 print:hidden">
      <div className="flex flex-wrap items-center gap-3">
        <AdminButton tone="outline" busy={outcome.state === "busy"} onClick={download}>
          {outcome.state === "busy" ? "Preparing CSV…" : "Download CSV"}
        </AdminButton>
        <Link
          href={`/admin/print/${reportKey}${query ? `?${query}` : ""}`}
          className="inline-flex min-h-11 items-center rounded-xl border border-line bg-white px-4 text-sm font-semibold text-navy hover:border-navy"
        >
          Print or save as PDF
        </Link>
        <span className="text-xs leading-relaxed text-slate-text">
          With the filters shown below, at most {EXPORT_LIMIT.toLocaleString("en-IN")} rows. Each export is recorded in
          the audit log.
        </span>
      </div>
      {outcome.state === "busy" && (
        <p role="status" className="flex items-center gap-2 text-sm text-slate-text">
          <Spinner /> Preparing the CSV file…
        </p>
      )}
      {outcome.state === "done" && (
        <Alert tone="success" title="CSV downloaded.">
          {outcome.filename}: {outcome.rows.toLocaleString("en-IN")} {outcome.rows === 1 ? "row" : "rows"}. The download
          is recorded in the audit log.
        </Alert>
      )}
      {failed && (
        <Alert tone="error" title={failed.title}>
          {failed.text}
        </Alert>
      )}
    </section>
  );
}

/* --- The print view (/admin/print/<key>) ------------------------------------------------- */

const ALLOWED = ["/admin"];

export function PrintScreen({ reportKey }: { reportKey: string }) {
  const { ok, session } = useSessionRoute(ALLOWED);
  if (!ok || session.state !== "authenticated") return <AuthLoading />;
  return <PrintReport reportKey={reportKey} email={session.user.email} />;
}

type Loaded = { data: PrintAnswer | null; error: AdminApiError | null };

function PrintReport({ reportKey, email }: { reportKey: string; email: string }) {
  const query = useSearchParams().toString();
  const [state, setState] = useState<Loaded>({ data: null, error: null });
  const asked = useRef("");

  const load = useCallback(() => {
    setState({ data: null, error: null });
    adminApi<PrintAnswer>(`reports/${reportKey}/export/${query ? `?${query}` : ""}`, {
      method: "POST",
      body: { format: "print" },
    })
      .then((data) => setState({ data, error: null }))
      .catch((error: unknown) =>
        setState({ data: null, error: error instanceof AdminApiError ? error : new AdminApiError(0, null) }),
      );
  }, [reportKey, query]);

  useEffect(() => {
    // Exactly one request (and one audit entry) per opening, also in development.
    const id = `${reportKey}?${query}`;
    if (asked.current === id) return;
    asked.current = id;
    load();
  }, [reportKey, query, load]);

  const back = `/admin/reports/${reportKey}${query ? `?${query}` : ""}`;
  const { data, error } = state;
  return (
    <div className="report-print-page min-h-dvh bg-mist/40 print:bg-white">
      <div className="sticky top-0 z-10 border-b border-line bg-white/95 px-4 py-3 backdrop-blur print:hidden sm:px-8">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-3">
          <Link href={back} className="text-sm font-semibold text-blue-bright hover:underline">
            ← Back to the report
          </Link>
          <div className="flex flex-wrap items-center gap-3">
            {data && (
              <span className="text-xs text-slate-text">
                In the print window, choose “Save as PDF” to keep a PDF copy.
              </span>
            )}
            {!error && (
              <AdminButton tone="primary" disabled={!data} onClick={() => window.print()}>
                Print or save as PDF
              </AdminButton>
            )}
          </div>
        </div>
      </div>

      <main id="main-content" tabIndex={-1} className="mx-auto max-w-6xl px-4 py-6 outline-none sm:px-8 print:max-w-none print:p-0">
        {!data && !error && (
          <p role="status" className="flex items-center gap-2 text-sm text-slate-text">
            <Spinner /> Preparing the printable report…
          </p>
        )}
        {error && error.status === 403 && (
          <EmptyState title="Your role cannot print or export this report">
            Ask a Super Admin if you need a copy.
          </EmptyState>
        )}
        {error && error.status !== 403 && (
          <div className="space-y-3">
            <Alert tone="error" title={error.code === "too_many_rows" ? "This report is too long to print." : "The printable report could not be prepared."}>
              {error.message}
            </Alert>
            <AdminButton tone="outline" onClick={load}>
              Try again
            </AdminButton>
          </div>
        )}
        {data && <PrintedReport data={data} email={email} />}
      </main>
    </div>
  );
}

function PrintedReport({ data, email }: { data: PrintAnswer; email: string }) {
  return (
    <article className="rounded-2xl border border-line bg-white p-5 shadow-soft sm:p-8 print:rounded-none print:border-0 print:p-0 print:shadow-none">
      <header className="border-b-2 border-gold pb-4">
        <p className="text-xs font-semibold tracking-[0.18em] text-gold-dark uppercase">RULINGMIND Academy · Admin report</p>
        <h1 className="mt-1 font-display text-2xl font-semibold text-navy sm:text-3xl print:text-2xl">{data.title}</h1>
        <p className="mt-1 text-sm text-slate-text">{data.description}</p>
        <dl className="mt-3 grid gap-x-6 gap-y-1 text-sm text-navy sm:grid-cols-2">
          <div>
            <dt className="inline font-semibold">Prepared: </dt>
            <dd className="inline">{formatDateTime(data.generatedAt)}</dd>
          </div>
          <div>
            <dt className="inline font-semibold">By: </dt>
            <dd className="inline">{email}</dd>
          </div>
          <div className="sm:col-span-2">
            <dt className="inline font-semibold">Filters: </dt>
            <dd className="inline">
              {data.filterWords.length ? data.filterWords.map((f) => `${f.name}: ${f.value}`).join(" · ") : "None"}
            </dd>
          </div>
          {data.scope && (
            <div className="sm:col-span-2">
              <dt className="inline font-semibold">Activity shown: </dt>
              <dd className="inline">{data.scope === "all" ? "Everyone's activity" : "Only the activity of the person who prepared it"}</dd>
            </div>
          )}
        </dl>
      </header>

      {data.rows.length === 0 ? (
        <p className="mt-6 text-sm text-slate-text">Nothing to show with these filters.</p>
      ) : (
        <div className="mt-5 overflow-x-auto print:overflow-visible">
          <table className="w-full min-w-[56rem] border-collapse text-left text-xs leading-snug print:min-w-0 print:text-[8pt]">
            <caption className="sr-only">{data.title}</caption>
            <thead>
              <tr className="border-b-2 border-navy">
                {data.head.map((name) => (
                  <th key={name} scope="col" className="px-2 py-2 align-bottom font-semibold text-navy">
                    {name}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {data.rows.map((row, n) => (
                <tr key={n} className="border-b border-line break-inside-avoid odd:bg-mist/40 print:odd:bg-transparent">
                  {row.map((cell, i) => (
                    <td key={i} className="px-2 py-1.5 align-top break-words text-navy">
                      {cell === "" ? "—" : cell}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      <footer className="mt-5 flex flex-wrap justify-between gap-2 border-t border-line pt-3 text-xs text-slate-text">
        <span>
          {data.rowCount.toLocaleString("en-IN")} {data.rowCount === 1 ? "row" : "rows"} · counts only, worked out from the
          records as they were when prepared
        </span>
        <span>Internal report: not for publication.</span>
      </footer>
    </article>
  );
}
