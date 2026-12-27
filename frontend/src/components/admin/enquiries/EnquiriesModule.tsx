"use client";

import Link from "next/link";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { useEffect, useId, useState, type FormEvent } from "react";

import { EnquiryStatusBadge, describeError, RetentionNote } from "@/components/admin/enquiries/parts";
import { AdminButton, Alert, EmptyState, PageTitle, Panel, SelectField, Spinner, TextField } from "@/components/admin/ui";
import { formatDateTime } from "@/lib/admin/api";
import {
  FILTER_NAMES,
  loadList,
  loadOverview,
  NO_FILTERS,
  type EnquiryOverview,
  type EnquiryPage,
  type Filters,
} from "@/lib/admin/enquiries";

/* --- Filters live in the address (no personal details); the search term does not --- */

function useEnquiryFilters() {
  const search = useSearchParams();
  const router = useRouter();
  const pathname = usePathname();
  const values = Object.fromEntries(FILTER_NAMES.map((name) => [name, search.get(name) ?? ""])) as Filters;
  const go = (next: Filters) => {
    const params = new URLSearchParams(FILTER_NAMES.filter((name) => next[name]).map((name) => [name, next[name]]));
    const text = params.toString();
    router.replace(text ? `${pathname}?${text}` : pathname, { scroll: false });
  };
  return {
    values,
    key: FILTER_NAMES.map((name) => values[name]).join("|"),
    active: FILTER_NAMES.some((name) => name !== "page" && name !== "sort" && values[name]),
    /** Any change except the page number starts again at page 1. */
    set: (name: keyof Filters, value: string) =>
      go({ ...values, [name]: value, ...(name === "page" ? {} : { page: "" }) }),
    clear: () => go({ ...NO_FILTERS, sort: values.sort }),
  };
}

function hrefWith(filters: Partial<Filters>) {
  const params = new URLSearchParams(Object.entries(filters).filter(([, v]) => v) as [string, string][]);
  const text = params.toString();
  return text ? `/admin/enquiries?${text}` : "/admin/enquiries";
}

/* --- Overview ------------------------------------------------------------------------------ */

const cardLink =
  "admin-panel card-premium block rounded-[var(--radius-card)] border border-line bg-white p-5 shadow-soft " +
  "hover:border-navy/30 focus-visible:ring-4 focus-visible:ring-blue-bright/25 focus-visible:outline-none";

function CountCard({ label, value, note, href }: { label: string; value: number; note?: string; href: string }) {
  return (
    <Link href={href} scroll={false} className={cardLink}>
      <span className="block text-xs font-semibold tracking-wide text-slate-text uppercase">{label}</span>
      <span className="mt-1 block font-display text-3xl font-semibold text-navy">{value}</span>
      {note && <span className="mt-1 block text-sm text-slate-text">{note}</span>}
      <span className="sr-only"> Show these enquiries in the list.</span>
    </Link>
  );
}

function splitNote(split: { active: number; closed: number }) {
  return `${split.active} active · ${split.closed} closed`;
}

function Overview({ data }: { data: EnquiryOverview }) {
  const count = (status: string) => data.byStatus.find((s) => s.status === status)?.count ?? 0;
  return (
    <section aria-labelledby="enquiry-overview" className="flex flex-col gap-4">
      <h2 id="enquiry-overview" className="sr-only">
        Overview
      </h2>
      <div className="admin-stagger grid gap-4 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-6">
        <CountCard label="All enquiries" value={data.total} href={hrefWith({})} />
        <CountCard label="New" value={count("new")} href={hrefWith({ status: "new" })} />
        <CountCard label="In progress" value={count("in_progress")} href={hrefWith({ status: "in_progress" })} />
        <CountCard label="Closed" value={count("closed")} href={hrefWith({ status: "closed" })} />
        <CountCard
          label="Unassigned"
          value={data.unassigned.total}
          note={splitNote(data.unassigned)}
          href={hrefWith({ assigned: "none" })}
        />
        <CountCard
          label="Assigned to me"
          value={data.assignedToMe.total}
          note={splitNote(data.assignedToMe)}
          href={hrefWith({ assigned: "me" })}
        />
      </div>
      <p className="text-xs text-slate-text">
        &ldquo;Unassigned&rdquo; and &ldquo;Assigned to me&rdquo; include closed enquiries; active means New or In
        progress.
      </p>
      <Panel title="By form">
        <ul className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
          {data.byForm.map((form) => (
            <li key={form.form}>
              <Link
                href={hrefWith({ form: form.form })}
                scroll={false}
                className="flex items-center justify-between gap-3 rounded-xl border border-line px-4 py-3 text-sm hover:border-navy/30 hover:bg-mist focus-visible:ring-4 focus-visible:ring-blue-bright/25 focus-visible:outline-none"
              >
                <span className="font-semibold text-navy">{form.label}</span>
                <span className="font-display text-xl font-semibold text-navy">
                  {form.count}
                  <span className="sr-only"> enquiries. Show them in the list.</span>
                </span>
              </Link>
            </li>
          ))}
        </ul>
      </Panel>
      <RetentionNote message={data.retention.message} />
    </section>
  );
}

/* --- Filters and search -------------------------------------------------------------------- */

function FilterPanel({
  overview,
  filters,
}: {
  overview: EnquiryOverview | null;
  filters: ReturnType<typeof useEnquiryFilters>;
}) {
  const v = filters.values;
  const staff = overview?.staff ?? [];
  return (
    <Panel
      title="Filters"
      actions={
        filters.active ? (
          <AdminButton tone="ghost" onClick={filters.clear}>
            Clear filters
          </AdminButton>
        ) : undefined
      }
    >
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <SelectField
          label="Form"
          value={v.form}
          onChange={(value) => filters.set("form", value)}
          options={[{ value: "", label: "All forms" }, ...(overview?.forms ?? [])]}
        />
        <SelectField
          label="Status"
          value={v.status}
          onChange={(value) => filters.set("status", value)}
          options={[{ value: "", label: "All statuses" }, ...(overview?.statuses ?? [])]}
        />
        <SelectField
          label="Assigned to"
          value={v.assigned}
          onChange={(value) => filters.set("assigned", value)}
          options={[
            { value: "", label: "Anyone or no one" },
            { value: "me", label: "Me" },
            { value: "none", label: "No one (unassigned)" },
            ...staff.map((person) => ({ value: String(person.id), label: person.name })),
          ]}
        />
        <SelectField
          label="Duplicates"
          value={v.duplicates}
          onChange={(value) => filters.set("duplicates", value)}
          options={[
            { value: "", label: "All enquiries" },
            { value: "possible", label: "Possible duplicates (same mobile or email)" },
            { value: "marked", label: "Marked as duplicates" },
          ]}
        />
        <TextField label="Received from" type="date" value={v.from} onChange={(value) => filters.set("from", value)} />
        <TextField label="Received to" type="date" value={v.to} onChange={(value) => filters.set("to", value)} />
        <SelectField
          label="Order"
          value={v.sort}
          onChange={(value) => filters.set("sort", value)}
          options={[
            { value: "", label: "Newest first" },
            { value: "oldest", label: "Oldest first" },
          ]}
        />
      </div>
    </Panel>
  );
}

function SearchPanel({ applied, onSearch }: { applied: string; onSearch: (term: string) => void }) {
  const [term, setTerm] = useState(applied);
  const [error, setError] = useState<string | undefined>();
  const helpId = useId();
  const submit = (event: FormEvent) => {
    event.preventDefault();
    const value = term.trim();
    if (value && (value.length < 2 || value.length > 100)) {
      setError("Search with 2 to 100 characters.");
      return;
    }
    setError(undefined);
    onSearch(value);
  };
  return (
    <Panel title="Search">
      {/* role=search; the term is sent in a request body, never in the address */}
      <form role="search" aria-label="Search enquiries" onSubmit={submit} className="flex flex-col gap-3">
        <TextField
          id={`${helpId}-q`}
          label="Reference, name, mobile number or email address"
          help="A reference, part of a name, a whole mobile number or a whole email address. The search is not saved in the page address or the browser history."
          value={term}
          onChange={setTerm}
          error={error}
          autoComplete="off"
          spellCheck={false}
          maxLength={100}
        />
        <div className="flex flex-wrap gap-2">
          <AdminButton type="submit">Search</AdminButton>
          {applied && (
            <AdminButton
              tone="outline"
              onClick={() => {
                setTerm("");
                setError(undefined);
                onSearch("");
              }}
            >
              Clear search
            </AdminButton>
          )}
        </div>
      </form>
    </Panel>
  );
}

/* --- The list ------------------------------------------------------------------------------ */

function Flags({ row }: { row: EnquiryPage["results"][number] }) {
  const flags = [];
  if (row.duplicateOf) flags.push(<span key="d">Duplicate of {row.duplicateOf}</span>);
  else if (row.possibleDuplicate) flags.push(<span key="p">Possible duplicate</span>);
  if (row.privacyRequest) flags.push(<span key="r">Privacy request</span>);
  if (!flags.length) return <span className="text-slate-text">—</span>;
  return <span className="flex flex-col gap-0.5 text-xs font-semibold text-[#7a5c1e]">{flags}</span>;
}

function EnquiryTable({ data, filtered }: { data: EnquiryPage; filtered: boolean }) {
  if (!data.results.length)
    return (
      <EmptyState title={filtered ? "No enquiries match" : "No enquiries yet"}>
        {filtered
          ? "Try other filters or another search."
          : "The six public forms are switched off, so no enquiries have arrived."}
      </EmptyState>
    );
  return (
    <div className="-mx-5 overflow-x-auto sm:-mx-6">
      <table className="admin-table w-full min-w-[52rem] text-left text-sm">
        <caption className="sr-only">
          Enquiries, page {data.page} of {data.pages}. Contact details are shown only when an enquiry is opened.
        </caption>
        <thead>
          <tr className="border-b border-line text-xs font-semibold tracking-wide text-slate-text uppercase">
            {["Reference", "Form", "Received", "Name", "Class", "Status", "Assigned to", "Flags"].map((h, i) => (
              <th key={h} scope="col" className={i === 0 ? "px-5 py-2.5 sm:px-6" : i === 7 ? "px-5 py-2.5 sm:px-6" : "px-3 py-2.5"}>
                {h}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {data.results.map((row) => (
            <tr key={row.reference} className="border-b border-line/70 last:border-0">
              <th scope="row" className="px-5 py-3 font-normal whitespace-nowrap sm:px-6">
                <Link
                  href={`/admin/enquiries/${row.reference}`}
                  className="rounded font-mono font-semibold text-blue-bright hover:underline focus-visible:ring-2 focus-visible:ring-blue-bright focus-visible:outline-none"
                >
                  {row.reference}
                </Link>
              </th>
              <td className="px-3 py-3 text-navy">{row.formLabel}</td>
              <td className="px-3 py-3 whitespace-nowrap text-slate-text">{formatDateTime(row.receivedAt)}</td>
              <td className="max-w-[12rem] truncate px-3 py-3 text-navy">{row.name}</td>
              <td className="px-3 py-3 whitespace-nowrap text-slate-text">
                {row.studentClass ? `Class ${row.studentClass}` : "—"}
              </td>
              <td className="px-3 py-3">
                <EnquiryStatusBadge status={row.status} label={row.statusLabel} />
              </td>
              <td className="max-w-[12rem] truncate px-3 py-3 text-navy">
                {row.assignedTo?.name ?? <span className="text-slate-text">No one</span>}
              </td>
              <td className="px-5 py-3 sm:px-6">
                <Flags row={row} />
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

/* --- The screen ---------------------------------------------------------------------------- */

export function EnquiriesModule() {
  const filters = useEnquiryFilters();
  const [overview, setOverview] = useState<EnquiryOverview | null>(null);
  const [overviewError, setOverviewError] = useState<string | null>(null);
  // The search term stays in memory only (owner decision E14).
  const [search, setSearch] = useState("");
  // Which request the shown result (or error) answers; loading = not the current one.
  const [result, setResult] = useState<{ want: string; data: EnquiryPage | null; error: string | null }>({
    want: "",
    data: null,
    error: null,
  });

  useEffect(() => {
    let alive = true;
    loadOverview()
      .then((value) => alive && setOverview(value))
      .catch((err) => alive && setOverviewError(describeError(err, "the enquiry overview")));
    return () => {
      alive = false;
    };
  }, []);

  const { values, key } = filters;
  const want = `${key}\n${search}`;
  useEffect(() => {
    let alive = true;
    loadList(values, search)
      .then((data) => alive && setResult({ want, data, error: null }))
      .catch(
        (err) =>
          alive && setResult((old) => ({ want, data: old.data, error: describeError(err, "the enquiries") })),
      );
    return () => {
      alive = false;
    };
    // `want` stands for every filter value and the search term.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [want]);
  const loading = result.want !== want;
  const { data, error } = result;

  const page = Number(values.page) || 1;
  const title = data
    ? `${data.total} ${data.total === 1 ? "enquiry" : "enquiries"}${search ? " found" : ""}`
    : "Enquiries";

  return (
    <>
      <PageTitle
        title="Enquiries"
        description="Enquiries sent through the six website forms. Mobile numbers, email addresses and messages are shown only when an enquiry is opened, and opening one is recorded in the audit log."
      />
      {overviewError ? <Alert tone="error">{overviewError}</Alert> : overview ? <Overview data={overview} /> : null}
      {!overview && !overviewError && (
        <p role="status" className="flex items-center gap-2 text-sm text-slate-text">
          <Spinner /> Loading the overview…
        </p>
      )}
      <SearchPanel
        applied={search}
        onSearch={(term) => {
          setSearch(term);
          if (values.page) filters.set("page", "");
        }}
      />
      <FilterPanel overview={overview} filters={filters} />
      <Panel title={title} actions={loading ? <Spinner className="text-gold" /> : undefined}>
        <div aria-live="polite" className="sr-only">
          {loading ? "Loading enquiries…" : data ? `${title}.` : ""}
        </div>
        {error && (
          <div className="mb-4">
            <Alert tone="error">{error}</Alert>
          </div>
        )}
        {data && (
          <div aria-busy={loading || undefined}>
            <EnquiryTable data={data} filtered={filters.active || Boolean(search)} />
            {data.pages > 1 && (
              <nav aria-label="Enquiry pages" className="mt-4 flex items-center justify-between gap-3">
                <AdminButton
                  tone="outline"
                  disabled={page <= 1 || loading}
                  onClick={() => filters.set("page", page - 1 > 1 ? String(page - 1) : "")}
                >
                  Previous
                </AdminButton>
                <p className="text-sm text-slate-text">
                  Page {data.page} of {data.pages}
                </p>
                <AdminButton
                  tone="outline"
                  disabled={page >= data.pages || loading}
                  onClick={() => filters.set("page", String(page + 1))}
                >
                  Next
                </AdminButton>
              </nav>
            )}
          </div>
        )}
      </Panel>
    </>
  );
}
