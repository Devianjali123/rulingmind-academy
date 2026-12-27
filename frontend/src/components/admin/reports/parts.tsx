"use client";

import { usePathname, useRouter, useSearchParams } from "next/navigation";
import type { ReactNode } from "react";

import { AdminButton, Alert, Badge, EmptyState, Panel, SelectField, Spinner, TextField } from "@/components/admin/ui";
import { formatDateTime } from "@/lib/admin/api";
import { useReportApi, type Loaded, type ReportAnswer, type Series } from "@/lib/admin/reports";

/* --- Filters, kept in the page address so a filtered report can be reopened ---- */

export type FilterName =
  | "period"
  | "from"
  | "to"
  | "class"
  | "programme"
  | "board"
  | "subject"
  | "kind"
  | "status"
  | "actor"
  | "role";
const ORDER: FilterName[] = ["period", "from", "to", "class", "programme", "board", "subject", "kind", "status", "actor", "role"];
type Values = Record<FilterName, string>;
const EMPTY = Object.fromEntries(ORDER.map((name) => [name, ""])) as Values;

/** The filters in the address, limited to those this report understands
 * ("period" brings its own dates, "from" and "to"). */
export function useFilters(names: FilterName[]) {
  const search = useSearchParams();
  const router = useRouter();
  const pathname = usePathname();
  const allowed = names.includes("period") ? [...names, "from", "to"] : names;
  const values = Object.fromEntries(
    ORDER.map((name) => [name, (allowed.includes(name) && search.get(name)) || ""]),
  ) as Values;
  const query = new URLSearchParams(ORDER.filter((name) => values[name]).map((name) => [name, values[name]])).toString();
  const go = (next: Values) => {
    const params = new URLSearchParams(ORDER.filter((name) => next[name]).map((name) => [name, next[name]]));
    const text = params.toString();
    router.replace(text ? `${pathname}?${text}` : pathname, { scroll: false });
  };
  return {
    values,
    query,
    active: ORDER.some((name) => values[name]),
    set: (name: FilterName, value: string) => go({ ...values, [name]: value }),
    setMany: (changes: Partial<Values>) => go({ ...values, ...changes }),
    clear: () => go(EMPTY),
  };
}

type Option = { value: string; label: string };
type Named = { id: number; name: string };
type NamedList = { results: Named[] };

/** Choice lists for the filters, from the academic records (read only). */
function useChoices(resource: string, wanted: boolean): { options: Option[]; failed: boolean } {
  const state = useReportApi<NamedList>(wanted ? `academics/${resource}` : null);
  return {
    options: (state.data?.results ?? []).map((row) => ({ value: String(row.id), label: row.name })),
    failed: Boolean(state.error),
  };
}

/** Admin accounts, for the person filter (Super Admin only; the server checks). */
function usePeople(wanted: boolean): { options: Option[]; failed: boolean } {
  const state = useReportApi<{ results: { id: number; email: string }[] }>(wanted ? "users" : null);
  return {
    options: (state.data?.results ?? []).map((row) => ({ value: String(row.id), label: row.email })),
    failed: Boolean(state.error),
  };
}

/** "2026-12-21" -> "21 Dec 2026". */
function dayWords(day: string) {
  return new Date(`${day}T00:00:00`).toLocaleDateString("en-IN", { day: "numeric", month: "short", year: "numeric" });
}

const CLASS_OPTIONS: Option[] = [6, 7, 8, 9, 10, 11, 12].map((n) => ({ value: String(n), label: `Class ${n}` }));
const ROLE_OPTIONS: Option[] = [
  { value: "super_admin", label: "Super Admin" },
  { value: "publisher", label: "Publisher" },
  { value: "editor", label: "Editor" },
  { value: "enquiry_manager", label: "Enquiry Manager" },
  { value: "viewer", label: "Viewer" },
];
const PERIOD_OPTIONS: Option[] = [
  { value: "", label: "Last 30 days" },
  { value: "7d", label: "Last 7 days" },
  { value: "90d", label: "Last 90 days" },
  { value: "1y", label: "Last year" },
  { value: "custom", label: "Choose dates…" },
];

function isoDay(offset = 0) {
  const day = new Date(Date.now() + offset * 86_400_000);
  return `${day.getFullYear()}-${String(day.getMonth() + 1).padStart(2, "0")}-${String(day.getDate()).padStart(2, "0")}`;
}

export function FilterBar({
  label,
  names,
  filters,
  statuses,
  kinds,
  answer,
}: {
  label: string;
  names: FilterName[];
  filters: ReturnType<typeof useFilters>;
  statuses: Record<string, string>;
  kinds?: Record<string, string>;
  answer: ReportAnswer | null;
}) {
  const programmes = useChoices("programmes", names.includes("programme"));
  const boards = useChoices("boards", names.includes("board"));
  const subjects = useChoices("subjects", names.includes("subject"));
  const people = usePeople(names.includes("actor"));
  const lists: Partial<Record<FilterName, { title: string; all: string; options: Option[]; failed?: boolean }>> = {
    class: { title: "Class", all: "All classes (6–12)", options: CLASS_OPTIONS },
    programme: { title: "Programme", all: "All programmes", ...programmes },
    board: { title: "Board", all: "All boards", ...boards },
    subject: { title: "Subject", all: "All subjects", ...subjects },
    kind: {
      title: "Page type",
      all: "Every page type",
      options: Object.entries(kinds ?? {}).map(([value, text]) => ({ value, label: text })),
    },
    status: {
      title: "Status",
      all: "Every status",
      options: Object.entries(statuses).map(([value, text]) => ({ value, label: text })),
    },
    actor: { title: "Person", all: "Everyone", ...people },
    role: { title: "Role", all: "Every role", options: ROLE_OPTIONS },
  };
  const { values } = filters;
  const custom = Boolean(values.from || values.to);
  // A value the server did not use (for example an old link) is said plainly.
  const ignored: string[] = [];
  if (answer) {
    for (const name of names) {
      if (name === "period") {
        if (custom && !("from" in answer.filters)) ignored.push("Dates");
        else if (!custom && values.period && answer.filters.period !== values.period) ignored.push("Period");
      } else if (values[name] && !(name in answer.filters)) ignored.push(lists[name]?.title ?? name);
    }
  }
  // A range longer than a year is shortened by the server: say which days the report covers.
  const from = answer && typeof answer.filters.from === "string" ? answer.filters.from : null;
  const to = answer && typeof answer.filters.to === "string" ? answer.filters.to : null;
  const shortened = custom && from && to && from !== values.from;
  return (
    <Panel>
      <div role="search" aria-label={label} className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3 2xl:grid-cols-5">
        {names.map((name) => {
          if (name === "period") {
            return (
              <SelectField
                key={name}
                label="Period"
                value={custom ? "custom" : values.period}
                onChange={(next) =>
                  next === "custom"
                    ? filters.setMany({ period: "", from: isoDay(-29), to: isoDay() })
                    : filters.setMany({ period: next, from: "", to: "" })
                }
                options={PERIOD_OPTIONS}
              />
            );
          }
          const list = lists[name]!;
          const value = values[name];
          const options = [{ value: "", label: list.all }, ...list.options];
          if (value && !options.some((option) => option.value === value)) options.push({ value, label: "(not found)" });
          return (
            <SelectField
              key={name}
              label={list.title}
              help={list.failed ? "This list could not be loaded." : undefined}
              value={value}
              onChange={(next) => filters.set(name, next)}
              options={options}
            />
          );
        })}
        {names.includes("period") && custom && (
          <>
            <TextField label="From" type="date" value={values.from} max={values.to || isoDay()} onChange={(next) => filters.set("from", next)} />
            <TextField label="To" type="date" value={values.to} max={isoDay()} onChange={(next) => filters.set("to", next)} />
          </>
        )}
      </div>
      <div className="mt-4 flex flex-wrap items-center gap-3">
        {filters.active && (
          <AdminButton tone="outline" onClick={filters.clear}>
            Clear filters
          </AdminButton>
        )}
        {ignored.length > 0 && (
          <p className="text-sm text-slate-text">Not used, because the value is not valid: {ignored.join(", ")}.</p>
        )}
        {shortened && (
          <p className="text-sm font-semibold text-navy">
            Shortened to one year: this report covers {dayWords(from)} to {dayWords(to)}.
          </p>
        )}
        {names.includes("period") && (
          <p className="text-sm text-slate-text">At most one year: the audit log keeps events for one year.</p>
        )}
      </div>
    </Panel>
  );
}

/* --- Loading, failed, refused ------------------------------------------------- */

export function ReportStates<T extends ReportAnswer>({
  state,
  label,
  children,
}: {
  state: Loaded<T>;
  label: string;
  children: (data: T) => ReactNode;
}) {
  if (state.error?.status === 403) {
    return (
      <EmptyState title="Your role cannot open this report">Ask a Super Admin if you need access.</EmptyState>
    );
  }
  if (state.error) {
    return (
      <div className="flex flex-col items-start gap-3">
        <Alert tone="error" title="This report could not be loaded.">
          {state.error.message}
        </Alert>
        <AdminButton tone="outline" onClick={state.reload}>
          Try again
        </AdminButton>
      </div>
    );
  }
  if (!state.data) {
    return (
      <p role="status" className="flex items-center gap-2 text-sm text-slate-text">
        <Spinner /> {label}
      </p>
    );
  }
  return (
    <>
      <p className="text-xs text-slate-text">
        Worked out {formatDateTime(state.data.generatedAt)} from the records as they are now. Opening a report changes
        nothing.
      </p>
      {children(state.data)}
    </>
  );
}

/* --- Small pieces ---------------------------------------------------------------- */

type Tone = "navy" | "gold" | "green" | "red" | "slate";

const STATE_TONE: Record<string, Tone> = {
  entered: "green",
  available: "green",
  active: "green",
  open: "green",
  partly: "gold",
  planned: "gold",
  paused: "gold",
  full: "gold",
  not_entered: "slate",
  no_place: "slate",
  not_offered: "navy",
  closed: "navy",
  hidden: "navy",
};

/** A status in words. "Not entered yet" (dashed) never looks like a decision. */
export function StateBadge({ state, label }: { state: string; label: string }) {
  const badge = <Badge tone={STATE_TONE[state] ?? "slate"}>{label}</Badge>;
  return state === "not_entered" || state === "no_place" ? (
    <span className="rounded-full outline-1 outline-offset-1 outline-line outline-dashed">{badge}</span>
  ) : (
    badge
  );
}

/** Counts by status, in a fixed order; a status with no record is left out. */
export function StatusCounts({ counts, labels }: { counts: Partial<Record<string, number>>; labels: Record<string, string> }) {
  const shown = Object.keys(labels).filter((key) => (counts[key] ?? 0) > 0);
  if (shown.length === 0) return <span className="text-sm text-slate-text">None</span>;
  return (
    <span className="flex flex-wrap gap-1.5">
      {shown.map((key) => (
        <StateBadge key={key} state={key} label={`${labels[key]}: ${counts[key]}`} />
      ))}
    </span>
  );
}

export function Figures({ items }: { items: { label: string; value: ReactNode; note?: string }[] }) {
  return (
    <ul className="grid grid-cols-2 gap-3 sm:gap-4 lg:grid-cols-4">
      {items.map((item) => (
        <li key={item.label} className="rounded-[var(--radius-card)] border border-line bg-white p-4 shadow-soft sm:p-5">
          <p className="text-sm font-semibold text-navy">{item.label}</p>
          <p className="mt-1 font-display text-2xl font-semibold text-navy tabular-nums sm:text-3xl">{item.value}</p>
          {item.note && <p className="mt-1 text-xs leading-relaxed text-slate-text sm:text-sm">{item.note}</p>}
        </li>
      ))}
    </ul>
  );
}

/** A plain table. Wide tables scroll inside their panel on small screens, as elsewhere in the console. */
export function Table({
  caption,
  head,
  rows,
  minWidth = "40rem",
}: {
  caption: string;
  head: string[];
  rows: { key: string | number; cells: ReactNode[] }[];
  minWidth?: string;
}) {
  return (
    <div className="-mx-5 overflow-x-auto sm:-mx-6">
      <table className="admin-table w-full text-left text-sm" style={{ minWidth }}>
        <caption className="sr-only">{caption}</caption>
        <thead>
          <tr>
            {head.map((title, n) => (
              <th key={title} scope="col" className={n === 0 ? "px-5 py-2.5 sm:px-6" : "px-3 py-2.5"}>
                {title}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => (
            <tr key={row.key}>
              {row.cells.map((cell, n) =>
                n === 0 ? (
                  <th key={n} scope="row" className="px-5 py-3 align-top font-semibold text-navy sm:px-6">
                    {cell}
                  </th>
                ) : (
                  <td key={n} className="px-3 py-3 align-top text-slate-text">
                    {cell}
                  </td>
                ),
              )}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export function NoMatch({ filtered, what }: { filtered: boolean; what: string }) {
  return filtered ? (
    <EmptyState title={`No ${what} match these filters`}>Change or clear the filters to see more.</EmptyState>
  ) : (
    <EmptyState title={`No ${what} entered yet`}>
      They appear here once they are added in Academic records. This report never fills anything in.
    </EmptyState>
  );
}

/* --- A compact bar chart of counts (plain CSS: no chart library, no animation) ---- */

const SIZE_WORD = { day: "day", week: "week", month: "month" } as const;

function shortDate(value: string) {
  return new Date(`${value}T00:00:00`).toLocaleDateString("en-IN", { day: "numeric", month: "short" });
}

/** Real counts per period. Each bar is as tall as its count compared with the
 * largest one; a table with the same figures is there for screen readers. */
export function CountChart({ title, series }: { title: string; series: Series }) {
  const total = series.points.reduce((sum, point) => sum + point.count, 0);
  const top = Math.max(1, ...series.points.map((point) => point.count));
  const first = series.points[0]?.start;
  const last = series.points.at(-1)?.start;
  return (
    <figure className="rounded-xl border border-line bg-white p-4">
      <figcaption className="flex flex-wrap items-baseline justify-between gap-2">
        <span className="text-sm font-semibold text-navy">{title}</span>
        <span className="text-xs text-slate-text">
          {total} in total, per {SIZE_WORD[series.size]}
        </span>
      </figcaption>
      {total === 0 ? (
        <p className="mt-3 text-sm text-slate-text">None in this period.</p>
      ) : (
        <>
          <div aria-hidden="true" className="mt-3 flex h-24 items-end gap-px sm:gap-0.5">
            {series.points.map((point) => (
              <div
                key={point.start}
                title={`${shortDate(point.start)}: ${point.count}`}
                className={point.count ? "min-w-0 flex-1 rounded-t-sm bg-navy" : "min-w-0 flex-1 rounded-t-sm bg-line"}
                style={{ height: point.count ? `${Math.max(6, (point.count / top) * 100)}%` : "2px" }}
              />
            ))}
          </div>
          {first && last && (
            <div aria-hidden="true" className="mt-1 flex justify-between text-xs text-slate-text">
              <span>{shortDate(first)}</span>
              <span>{shortDate(last)}</span>
            </div>
          )}
          <table className="sr-only">
            <caption>{title}</caption>
            <thead>
              <tr>
                <th scope="col">From</th>
                <th scope="col">Count</th>
              </tr>
            </thead>
            <tbody>
              {series.points.map((point) => (
                <tr key={point.start}>
                  <td>{shortDate(point.start)}</td>
                  <td>{point.count}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </>
      )}
    </figure>
  );
}
