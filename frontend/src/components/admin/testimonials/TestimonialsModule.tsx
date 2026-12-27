"use client";

/**
 * Stage 5-4: the testimonials dashboard and list. Counts link to the list;
 * filters sit in the address (no personal details); the search term stays in
 * memory and is sent in a POST body. No wording or consent detail is listed.
 */

import Link from "next/link";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { useEffect, useId, useState, type FormEvent } from "react";

import { linkButton } from "@/components/admin/cms";
import { describeError, StatusBadge } from "@/components/admin/testimonials/parts";
import { AdminButton, Alert, EmptyState, PageTitle, Panel, SelectField, Spinner, TextField } from "@/components/admin/ui";
import { formatDateTime } from "@/lib/admin/api";
import { useAdminSession } from "@/lib/admin/session";
import {
  FILTER_NAMES,
  loadList,
  loadOverview,
  NO_FILTERS,
  type Filters,
  type TestimonialOverview,
  type TestimonialPage,
  type TestimonialRow,
} from "@/lib/admin/testimonials";

function useFilters() {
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
    set: (name: keyof Filters, value: string) =>
      go({ ...values, [name]: value, ...(name === "page" ? {} : { page: "" }) }),
    clear: () => go({ ...NO_FILTERS, sort: values.sort }),
  };
}

function hrefWith(filters: Partial<Filters>) {
  const params = new URLSearchParams(Object.entries(filters).filter(([, v]) => v) as [string, string][]);
  const text = params.toString();
  return text ? `/admin/testimonials?${text}` : "/admin/testimonials";
}

const cardLink =
  "admin-panel card-premium block min-w-0 rounded-[var(--radius-card)] border border-line bg-white p-4 shadow-soft sm:p-5 " +
  "hover:border-navy/30 focus-visible:ring-4 focus-visible:ring-blue-bright/25 focus-visible:outline-none";

function CountCard({ label, value, note, href }: { label: string; value: number; note?: string; href: string }) {
  return (
    <Link href={href} scroll={false} className={cardLink}>
      <span className="block text-xs font-semibold tracking-wide break-words text-slate-text uppercase">{label}</span>
      <span className="mt-1 block font-display text-3xl font-semibold text-navy">{value}</span>
      {note && <span className="mt-1 block text-sm text-slate-text">{note}</span>}
      <span className="sr-only"> Show these testimonials in the list.</span>
    </Link>
  );
}

function Overview({ data }: { data: TestimonialOverview }) {
  const c = data.counts;
  return (
    <section aria-labelledby="testimonial-overview" className="flex flex-col gap-4">
      <h2 id="testimonial-overview" className="sr-only">
        Overview
      </h2>
      <div className="admin-stagger grid grid-cols-2 gap-3 sm:gap-4 lg:grid-cols-3 xl:grid-cols-6">
        <CountCard label="All testimonials" value={c.total} href={hrefWith({})} />
        <CountCard label="Draft" value={c.draft} href={hrefWith({ status: "draft" })} />
        <CountCard label="In review" value={c.in_review} href={hrefWith({ status: "in_review" })} />
        <CountCard label="Published" value={c.published} href={hrefWith({ status: "published" })} />
        <CountCard label="Unpublished" value={c.unpublished} href={hrefWith({ status: "unpublished" })} />
        <CountCard label="Archived" value={c.archived} href={hrefWith({ status: "archived" })} />
      </div>
      <div className="admin-stagger grid grid-cols-2 gap-3 sm:grid-cols-3 sm:gap-4">
        <CountCard
          label="Consent incomplete"
          value={c.consentIncomplete}
          note="Not archived; cannot be published yet"
          href={hrefWith({ consent: "incomplete" })}
        />
        <CountCard
          label="Consent withdrawn"
          value={c.consentWithdrawn}
          note="Archived for good; never republished"
          href={hrefWith({ consent: "withdrawn" })}
        />
        <CountCard
          label="Review reminders"
          value={c.reviewDue}
          note={`Review date within ${data.limits.reviewReminderDays} days (reminder only)`}
          href={hrefWith({ review: "due" })}
        />
      </div>
      <p className="rounded-xl border border-line bg-mist px-4 py-3 text-sm text-slate-text">
        {data.notice} Testimonials are not shown on the website yet.
      </p>
    </section>
  );
}

function FilterPanel({ overview, filters }: { overview: TestimonialOverview | null; filters: ReturnType<typeof useFilters> }) {
  const v = filters.values;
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
          label="Status"
          value={v.status}
          onChange={(value) => filters.set("status", value)}
          options={[{ value: "", label: "All statuses" }, ...(overview?.choices.status ?? [])]}
        />
        <SelectField
          label="Role"
          value={v.role}
          onChange={(value) => filters.set("role", value)}
          options={[{ value: "", label: "All roles" }, ...(overview?.choices.personRole ?? [])]}
        />
        <SelectField
          label="Class"
          value={v.class}
          onChange={(value) => filters.set("class", value)}
          options={[
            { value: "", label: "All classes" },
            ...[6, 7, 8, 9, 10, 11, 12].map((n) => ({ value: String(n), label: `Class ${n}` })),
          ]}
        />
        <SelectField
          label="Programme"
          value={v.programme}
          onChange={(value) => filters.set("programme", value)}
          options={[
            { value: "", label: "All programmes" },
            ...(overview?.programmes ?? []).map((p) => ({ value: p.key, label: p.name })),
          ]}
        />
        <SelectField
          label="Consent"
          value={v.consent}
          onChange={(value) => filters.set("consent", value)}
          options={[
            { value: "", label: "Any consent state" },
            { value: "complete", label: "Complete" },
            { value: "incomplete", label: "Incomplete" },
            { value: "withdrawn", label: "Withdrawn" },
          ]}
        />
        <SelectField
          label="Under 18"
          value={v.minor}
          onChange={(value) => filters.set("minor", value)}
          options={[
            { value: "", label: "Any age" },
            { value: "yes", label: "Under 18 (parent or guardian consent)" },
            { value: "no", label: "18 or over" },
          ]}
        />
        <SelectField
          label="Review reminder"
          value={v.review}
          onChange={(value) => filters.set("review", value)}
          options={[
            { value: "", label: "Any" },
            { value: "due", label: "Review date soon or past" },
          ]}
        />
        <SelectField
          label="Order"
          value={v.sort}
          onChange={(value) => filters.set("sort", value)}
          options={[
            { value: "", label: "Newest first" },
            { value: "oldest", label: "Oldest first" },
            { value: "updated", label: "Recently changed" },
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
      <form role="search" aria-label="Search testimonials" onSubmit={submit} className="flex flex-col gap-3">
        <TextField
          id={`${helpId}-q`}
          label="Reference, name, label or words"
          help="The search is not saved in the page address or the browser history."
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

function Flags({ row }: { row: TestimonialRow }) {
  const flags: string[] = [];
  if (row.consentWithdrawn) flags.push("Consent withdrawn");
  else if (!row.consentComplete) flags.push("Consent incomplete");
  if (row.subjectIsMinor) flags.push("Under 18");
  if (row.possibleClaim) flags.push("Possible claim: review");
  if (row.reviewDue) flags.push("Review reminder");
  if (row.hasPhoto) flags.push("Photo");
  if (!flags.length) return <span className="text-slate-text">—</span>;
  return (
    <ul className="flex flex-col gap-0.5 text-xs font-semibold text-[#7a5c1e]">
      {flags.map((flag) => (
        <li key={flag}>{flag}</li>
      ))}
    </ul>
  );
}

const ROLE_LABELS: Record<string, string> = { student: "Student", parent_guardian: "Parent or guardian", other: "Other" };

function TestimonialTable({ data, filtered, mayCreate }: { data: TestimonialPage; filtered: boolean; mayCreate: boolean }) {
  if (!data.results.length)
    return (
      <EmptyState title={filtered ? "No testimonials match" : "No testimonials yet"}>
        {filtered
          ? "Try other filters or another search."
          : mayCreate
            ? "Add a testimonial only with the person's consent, in their own words."
            : "Nothing has been added yet."}
      </EmptyState>
    );
  return (
    <div className="-mx-5 overflow-x-auto sm:-mx-6">
      <table className="admin-table w-full min-w-[48rem] text-left text-sm">
        <caption className="sr-only">
          Testimonials, page {data.page} of {data.pages}. Names are shown as the person chose.
        </caption>
        <thead>
          <tr className="border-b border-line text-xs font-semibold tracking-wide text-slate-text uppercase">
            {["Reference", "Shown as", "Role", "Class", "Status", "Changed", "Flags"].map((h, i) => (
              <th key={h} scope="col" className={i === 0 || i === 6 ? "px-5 py-2.5 sm:px-6" : "px-3 py-2.5"}>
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
                  href={`/admin/testimonials/${row.reference}`}
                  className="rounded font-mono font-semibold text-blue-bright hover:underline focus-visible:ring-2 focus-visible:ring-blue-bright focus-visible:outline-none"
                >
                  {row.reference}
                </Link>
              </th>
              <td className="max-w-[14rem] truncate px-3 py-3 text-navy">{row.displayName || "—"}</td>
              <td className="px-3 py-3 text-navy">{ROLE_LABELS[row.personRole] ?? row.personRole}</td>
              <td className="px-3 py-3 whitespace-nowrap text-slate-text">
                {row.classNumber ? `Class ${row.classNumber}` : row.programme ?? "—"}
              </td>
              <td className="px-3 py-3">
                <StatusBadge status={row.status} />
              </td>
              <td className="px-3 py-3 whitespace-nowrap text-slate-text">{formatDateTime(row.updatedAt)}</td>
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

export function TestimonialsModule() {
  const filters = useFilters();
  const { session } = useAdminSession();
  const user = session.state === "authenticated" ? session.user : null;
  const mayView = Boolean(user?.permissions.viewTestimonials);
  const mayCreate = Boolean(user?.permissions.editTestimonials);
  const [overview, setOverview] = useState<TestimonialOverview | null>(null);
  const [overviewError, setOverviewError] = useState<string | null>(null);
  const [search, setSearch] = useState("");
  const [result, setResult] = useState<{ want: string; data: TestimonialPage | null; error: string | null }>({
    want: "",
    data: null,
    error: null,
  });

  useEffect(() => {
    if (!mayView) return;
    let alive = true;
    loadOverview()
      .then((value) => alive && setOverview(value))
      .catch((err) => alive && setOverviewError(describeError(err, "the testimonials")));
    return () => {
      alive = false;
    };
  }, [mayView]);

  const { values, key } = filters;
  const want = `${key}\n${search}`;
  useEffect(() => {
    if (!mayView) return;
    let alive = true;
    loadList(values, search)
      .then((data) => alive && setResult({ want, data, error: null }))
      .catch((err) => alive && setResult((old) => ({ want, data: old.data, error: describeError(err, "the testimonials") })));
    return () => {
      alive = false;
    };
    // `want` stands for every filter value and the search term.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [want, mayView]);
  const loading = result.want !== want;
  const { data, error } = result;
  const page = Number(values.page) || 1;
  const title = data ? `${data.count} ${data.count === 1 ? "testimonial" : "testimonials"}${search ? " found" : ""}` : "Testimonials";

  if (!mayView)
    return (
      <>
        <PageTitle title="Testimonials" />
        <Alert tone="error">Your role cannot open testimonials. Ask a Super Admin if you need access.</Alert>
      </>
    );

  return (
    <>
      <PageTitle
        title="Testimonials"
        description="Words from students and parents, used only with recorded consent. Someone prepares a testimonial; a different Publisher or Super Admin approves and publishes it."
        actions={
          mayCreate ? (
            <Link href="/admin/testimonials/new" className={linkButton}>
              New testimonial
            </Link>
          ) : undefined
        }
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
          {loading ? "Loading testimonials…" : data ? `${title}.` : ""}
        </div>
        {error && (
          <div className="mb-4">
            <Alert tone="error">{error}</Alert>
          </div>
        )}
        {data && (
          <div aria-busy={loading || undefined}>
            <TestimonialTable data={data} filtered={filters.active || Boolean(search)} mayCreate={mayCreate} />
            {data.pages > 1 && (
              <nav aria-label="Testimonial pages" className="mt-4 flex items-center justify-between gap-3">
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
                <AdminButton tone="outline" disabled={page >= data.pages || loading} onClick={() => filters.set("page", String(page + 1))}>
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
