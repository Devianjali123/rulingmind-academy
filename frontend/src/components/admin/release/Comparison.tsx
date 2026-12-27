"use client";

import { useState } from "react";

import { AdminButton, Badge, EmptyState, Panel, useToast } from "@/components/admin/ui";
import { adminApi, AdminApiError } from "@/lib/admin/api";
import { sectionName, type EditablePage, type Library } from "@/lib/admin/editor";
import { wordsOf, type Difference, type Report, type SectionReport } from "@/lib/admin/release";
import { cn } from "@/lib/cn";

const STATE = {
  new: { label: "New", tone: "navy" },
  changed: { label: "Changed", tone: "navy" },
  same: { label: "No changes", tone: "slate" },
} as const;

/** Section by section: what is different, all its wording, and its own approval. */
export function Comparison({
  page,
  library,
  report,
  since,
  mayApprove,
  onChanged,
}: {
  page: EditablePage;
  library: Library;
  report: Report;
  /** What the draft is compared with, in words. Null when there is nothing earlier. */
  since: string | null;
  mayApprove: boolean;
  onChanged: () => void;
}) {
  const whole: Difference[] = [
    ...report.page,
    ...report.removed.map((section) => {
      const name = sectionName(library, section);
      return { label: `Section “${name.title}” (${name.label}) was deleted`, before: null, after: null };
    }),
    ...(report.reordered ? [{ label: "The sections are in a new order", before: null, after: null }] : []),
  ];
  return (
    <>
      {whole.length > 0 && (
        <Panel title="Changes to the whole page" description={`Compared with ${since}.`}>
          <Differences items={whole} />
        </Panel>
      )}
      <Panel
        title="Sections"
        description={`In the order of the page${since ? `, compared with ${since}` : ""}. Each section's wording is approved on its own.`}
      >
        {report.sections.length ? (
          <ol className="flex flex-col gap-4">
            {report.sections.map((item) => (
              <SectionCard key={item.section.id} item={item} page={page} library={library} mayApprove={mayApprove} onChanged={onChanged} />
            ))}
          </ol>
        ) : (
          <EmptyState title="This page has no sections yet" />
        )}
      </Panel>
    </>
  );
}

function SectionCard({
  item,
  page,
  library,
  mayApprove,
  onChanged,
}: {
  item: SectionReport;
  page: EditablePage;
  library: Library;
  mayApprove: boolean;
  onChanged: () => void;
}) {
  const toast = useToast();
  const [busy, setBusy] = useState(false);
  const { section, state, differences } = item;
  const { title, label } = sectionName(library, section);
  const approved = section.wording === "approved";
  const words = wordsOf(library, section);
  const mark = async () => {
    setBusy(true);
    try {
      await adminApi(`cms/pages/${page.id}/wording`, {
        method: "POST",
        body: { lockVersion: page.lockVersion, section: section.id, approved: !approved },
      });
      toast(approved ? `The wording of “${title}” is draft again.` : `The wording of “${title}” is approved. Nothing was published.`);
    } catch (problem) {
      toast(problem instanceof AdminApiError ? problem.message : "Something went wrong. Please try again.", "error");
    }
    onChanged();
    setBusy(false);
  };
  return (
    <li className={cn("rounded-2xl border p-4 sm:p-5", state === "same" ? "border-line" : "border-gold/60")}>
      <div className="flex flex-wrap items-start justify-between gap-x-4 gap-y-2">
        <div className="min-w-0">
          <h3 className="text-base font-bold break-words text-navy">{title}</h3>
          <p className="text-xs text-slate-text">{label}</p>
        </div>
        <span className="flex flex-wrap gap-1.5">
          <Badge tone={STATE[state].tone}>{STATE[state].label}</Badge>
          {!section.visible && <Badge tone="slate">Hidden</Badge>}
          <Badge tone={approved ? "green" : "gold"}>{approved ? "Wording approved" : "Draft wording"}</Badge>
        </span>
      </div>
      {differences.length > 0 && (
        <div className="mt-4">
          <Differences items={differences} />
        </div>
      )}
      <details className="mt-4 rounded-xl border border-line bg-mist/40">
        <summary className="min-h-11 cursor-pointer rounded-xl px-4 py-3 text-sm font-semibold text-navy focus-visible:ring-4 focus-visible:ring-blue-bright/25 focus-visible:outline-none">
          All wording of this section
        </summary>
        <div className="border-t border-line px-4 py-4 text-sm">
          {words.length ? (
            <dl className="flex flex-col gap-3">
              {words.map((row, n) => (
                <div key={n}>
                  <dt className="text-xs font-semibold text-slate-text">{row.label}</dt>
                  <dd className="break-words whitespace-pre-line text-navy">{row.text}</dd>
                </div>
              ))}
            </dl>
          ) : (
            <p className="text-slate-text">Nothing is written here.</p>
          )}
        </div>
      </details>
      {mayApprove && (
        <div className="mt-4 flex flex-wrap items-center gap-3">
          <AdminButton tone={approved ? "ghost" : "navy"} busy={busy} onClick={() => void mark()}>
            <span>
              {approved ? "Withdraw approval" : "Approve wording"}
              <span className="sr-only"> of {title}</span>
            </span>
          </AdminButton>
          {!approved && !section.visible && <p className="text-xs text-slate-text">Hidden sections can wait: visitors do not see them.</p>}
        </div>
      )}
    </li>
  );
}

export function Differences({ items }: { items: Difference[] }) {
  return (
    <ul className="flex flex-col gap-3">
      {items.map((item, n) => (
        <li key={n} className="rounded-xl border border-line bg-white p-3.5 text-sm">
          <p className="font-semibold break-words text-navy">{item.label}</p>
          {item.note && <p className="mt-1 text-slate-text">{item.note}</p>}
          {!item.note && item.before !== null && (
            <div className="mt-2 grid gap-3 md:grid-cols-2">
              <Side label="Before" text={item.before} className="border-red-700/25 bg-red-50/60" />
              <Side label="Now" text={item.after ?? ""} className="border-emerald-700/25 bg-emerald-50/70" />
            </div>
          )}
        </li>
      ))}
    </ul>
  );
}

function Side({ label, text, className }: { label: string; text: string; className: string }) {
  return (
    <div className={cn("min-w-0 rounded-lg border px-3 py-2", className)}>
      <p className="text-xs font-semibold text-slate-text">{label}</p>
      <p className="mt-0.5 break-words whitespace-pre-line text-navy">{text}</p>
    </div>
  );
}
