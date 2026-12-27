"use client";

import Link from "next/link";

import { Alert, Badge, EmptyState, Panel } from "@/components/admin/ui";
import {
  BATCH_FEE_FILTER_LABELS,
  BATCH_STATUS_LABELS,
  COURSE_STATUS_LABELS,
  formatAmount,
  ITEM_LABELS,
  OFFER_STATUS_LABELS,
  PERIOD_LABELS,
  useReportApi,
  type BatchesFeesFull,
  type ClassOfferFull,
  type CompletenessFull,
  type CompletenessItem,
  type OfferChoice,
  type ProgrammesFull,
  type ReportKey,
} from "@/lib/admin/reports";
import { cn } from "@/lib/cn";

import { FilterBar, Figures, NoMatch, ReportStates, StateBadge, StatusCounts, Table, useFilters } from "./parts";

/**
 * The academic reports R1–R4 (Stage R-3). Every figure comes from the
 * server's read-only report; this file only lays it out. Nothing here can
 * add, change or publish a record.
 */
export const ACADEMIC_SCREENS: Partial<Record<ReportKey, () => React.JSX.Element>> = {
  "academic-completeness": CompletenessScreen,
  "class-offer": ClassOfferScreen,
  "programmes-courses": ProgrammesScreen,
  "batches-fees": BatchesFeesScreen,
};

const classList = (numbers: number[]) => (numbers.length ? numbers.map((n) => `Class ${n}`).join(", ") : "—");
const plural = (n: number, one: string, many = `${one}s`) => `${n} ${n === 1 ? one : many}`;

/* --- R1: completeness of each class ---------------------------------------------- */

function CompletenessScreen() {
  const filters = useFilters(["class", "programme", "status"]);
  const state = useReportApi<CompletenessFull>(`reports/academic-completeness${filters.query ? `?${filters.query}` : ""}`);
  return (
    <>
      <FilterBar
        label="Academic completeness"
        names={["class", "programme", "status"]}
        filters={filters}
        statuses={ITEM_LABELS}
        answer={state.data}
      />
      <ReportStates state={state} label="Working out what has been entered…">
        {(data) =>
          data.classes.length === 0 ? (
            <NoMatch filtered={filters.active} what="classes" />
          ) : (
            <>
              <Alert tone="info">
                Each class is checked on its own, item by item. “Not entered yet” means nothing is recorded; it is
                never shown as a score. “No place to record this yet” means the records have no field for it.
              </Alert>
              <ul className="grid gap-4 lg:grid-cols-2">
                {data.classes.map((row) => (
                  <li key={row.number}>
                    <Panel
                      title={row.name}
                      description={
                        row.summary.nothingEntered
                          ? "Not entered yet"
                          : `${row.summary.entered} of ${row.summary.counted} items entered` +
                            (row.summary.partly ? `, ${row.summary.partly} partly` : "")
                      }
                      className="h-full"
                    >
                      {!row.isRecorded && (
                        <p className="mb-3 text-sm text-slate-text">This class has no record in Academic records yet.</p>
                      )}
                      {row.items.length === 0 ? (
                        <p className="text-sm text-slate-text">No item has this status.</p>
                      ) : (
                        <ul className="divide-y divide-line">
                          {row.items.map((item) => (
                            <li key={item.key} className="flex flex-wrap items-start justify-between gap-x-4 gap-y-1 py-2.5 first:pt-0 last:pb-0">
                              <div className="min-w-0">
                                <p className="text-sm font-semibold text-navy">{item.label}</p>
                                <p className="text-xs text-slate-text">{itemDetail(item)}</p>
                              </div>
                              <StateBadge state={item.state} label={ITEM_LABELS[item.state]} />
                            </li>
                          ))}
                        </ul>
                      )}
                    </Panel>
                  </li>
                ))}
              </ul>
            </>
          )
        }
      </ReportStates>
    </>
  );
}

/** The server's figures for one item, in words. */
function itemDetail({ key, detail: d }: CompletenessItem): string {
  const n = (name: string) => Number(d[name] ?? 0);
  const statuses = (value: unknown) => {
    const entries = Object.entries((value as Record<string, number>) ?? {});
    return entries.length
      ? entries.map(([k, v]) => `${OFFER_STATUS_LABELS[k as keyof typeof OFFER_STATUS_LABELS] ?? k} ${v}`).join(" · ")
      : "None recorded";
  };
  switch (key) {
    case "programme":
      return d.name ? String(d.name) : "No programme linked";
    case "boards":
    case "subjects":
      return statuses(d.byStatus);
    case "combinations":
      return n("expected") ? `${n("decided")} of ${n("expected")} decided` : "Needs boards and subjects first";
    case "subject_descriptions":
      return n("subjects") ? `${n("described")} of ${n("subjects")} subjects described` : "No subjects yet";
    case "class_subject_descriptions":
      return "The academic records have no field for this yet";
    case "courses":
      return plural(n("count"), "course");
    case "batches":
      return `${plural(n("count"), "batch", "batches")}, ${n("published")} published`;
    case "fees":
      return `${plural(n("count"), "fee")}, ${n("approved")} approved`;
    case "class_page":
      return d.page ? `${n("approved")} of ${plural(n("sections"), "shown section")} approved` : "No class page";
    case "class_page_published":
      return !d.page ? "No class page" : d.unpublishedChanges ? "Published, with unpublished changes" : "";
    case "seo":
      return d.page ? `${n("filled")} of ${n("of")} filled` : "No class page";
    case "images":
      return d.page ? plural(n("count"), "image") : "No class page";
    case "board_pages":
    case "subject_pages":
      return n("expected") ? `${n("made")} of ${n("expected")} made` : "Needs offered boards or subjects first";
    default:
      return "";
  }
}

/* --- R2: boards, subjects and combinations of each class --------------------------- */

function ClassOfferScreen() {
  const names = ["class", "programme", "board", "subject", "status"] as const;
  const filters = useFilters([...names]);
  const state = useReportApi<ClassOfferFull>(`reports/class-offer${filters.query ? `?${filters.query}` : ""}`);
  return (
    <>
      <FilterBar label="Subjects, boards and combinations" names={[...names]} filters={filters} statuses={OFFER_STATUS_LABELS} answer={state.data} />
      <ReportStates state={state} label="Loading boards, subjects and combinations…">
        {(data) => (
          <>
            <Alert tone="info">
              “Not offered” is a decision that was recorded. “Not entered yet” means no decision is recorded. They are
              always shown apart.
            </Alert>
            {data.boardsEntered === 0 && data.subjectsEntered === 0 ? (
              <EmptyState title="No board or subject entered yet">
                Boards and subjects appear here once they are added in Academic records.
              </EmptyState>
            ) : (
              <Panel title="All classes shown" description={`${plural(data.boardsEntered, "board")} and ${plural(data.subjectsEntered, "subject")} added. Each is counted once for every class shown.`}>
                <dl className="grid gap-4 md:grid-cols-3">
                  {(["boards", "subjects", "combinations"] as const).map((kind) => (
                    <div key={kind}>
                      <dt className="text-xs font-semibold text-slate-text capitalize">{kind}</dt>
                      <dd className="mt-1.5">
                        <StatusCounts counts={data.totals[kind]} labels={OFFER_STATUS_LABELS} />
                      </dd>
                    </div>
                  ))}
                </dl>
              </Panel>
            )}
            {data.classes.length === 0 ? (
              <NoMatch filtered={filters.active} what="classes" />
            ) : (
              data.classes.map((row) => (
                <Panel
                  key={row.number}
                  title={row.name}
                  description={row.isRecorded ? undefined : "This class has no record in Academic records yet."}
                >
                  <div className="grid gap-6 md:grid-cols-2">
                    <Choices title="Boards" rows={row.boards} />
                    <Choices title="Subjects" rows={row.subjects} />
                  </div>
                  <h3 className="mt-6 text-sm font-bold text-navy">Board and subject combinations</h3>
                  {row.combinations.length === 0 ? (
                    <p className="mt-2 text-sm text-slate-text">
                      {filters.active ? "None match these filters." : "None yet. They follow from the boards and subjects this class offers."}
                    </p>
                  ) : (
                    <div className="mt-2">
                      <Table
                        caption={`${row.name}: board and subject combinations`}
                        head={["Board", "Subject", "Status"]}
                        minWidth="22rem"
                        rows={row.combinations.map((c) => ({
                          key: `${c.boardId}-${c.subjectId}`,
                          cells: [c.board, c.subject, <StateBadge key="s" state={c.status} label={OFFER_STATUS_LABELS[c.status]} />],
                        }))}
                      />
                    </div>
                  )}
                </Panel>
              ))
            )}
          </>
        )}
      </ReportStates>
    </>
  );
}

function Choices({ title, rows }: { title: string; rows: OfferChoice[] }) {
  return (
    <section>
      <h3 className="text-sm font-bold text-navy">{title}</h3>
      {rows.length === 0 ? (
        <p className="mt-2 text-sm text-slate-text">None to show.</p>
      ) : (
        <ul className="mt-2 divide-y divide-line">
          {rows.map((row) => (
            <li key={row.id} className="flex flex-wrap items-center justify-between gap-2 py-2">
              <span className="text-sm text-navy">
                {row.name}
                {!row.isActive && <span className="ml-2 text-xs text-slate-text">(hidden)</span>}
              </span>
              <StateBadge state={row.status} label={OFFER_STATUS_LABELS[row.status]} />
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}

/* --- R3: programmes and courses ------------------------------------------------------ */

function ProgrammesScreen() {
  const names = ["class", "programme", "board", "subject", "status"] as const;
  const filters = useFilters([...names]);
  const state = useReportApi<ProgrammesFull>(`reports/programmes-courses${filters.query ? `?${filters.query}` : ""}`);
  return (
    <>
      <FilterBar label="Programmes and courses" names={[...names]} filters={filters} statuses={COURSE_STATUS_LABELS} answer={state.data} />
      <ReportStates state={state} label="Loading programmes and courses…">
        {(data) => (
          <>
            <Figures
              items={[
                { label: "Programmes", value: data.counts.programmes || "—", note: data.counts.programmes ? undefined : "Not entered yet" },
                { label: "Courses", value: data.counts.courses || "—", note: data.counts.courses ? `${data.counts.shown} shown here` : "Not entered yet" },
                { label: "Shown / hidden", value: `${data.counts.active} / ${data.counts.hidden}`, note: "Of the courses listed below" },
                { label: "Without subjects", value: data.counts.withoutSubjects, note: "Courses that cover no subject yet" },
              ]}
            />
            <Panel title="Programmes" description="Each programme with the classes linked to it.">
              {data.programmes.length === 0 ? (
                <NoMatch filtered={filters.active} what="programmes" />
              ) : (
                <Table
                  caption="Programmes"
                  head={["Programme", "Classes", "Courses", "Shown"]}
                  minWidth="30rem"
                  rows={data.programmes.map((p) => ({
                    key: p.id,
                    cells: [p.name, classList(p.classes), p.courses, p.isActive ? "Yes" : "Hidden"],
                  }))}
                />
              )}
              {data.classesWithoutProgramme.length > 0 && (
                <p className="mt-4 text-sm text-slate-text">
                  No programme linked yet: {classList(data.classesWithoutProgramme)}.
                </p>
              )}
            </Panel>
            <Panel title="Courses" description="What each course covers, and its batches and fees.">
              {data.courses.length === 0 ? (
                <NoMatch filtered={filters.active} what="courses" />
              ) : (
                <Table
                  caption="Courses"
                  head={["Course", "Classes", "Boards", "Subjects", "Batches", "Fees", "Shown"]}
                  minWidth="52rem"
                  rows={data.courses.map((c) => ({
                    key: c.id,
                    cells: [
                      c.name,
                      classList(c.classes),
                      c.boards.join(", ") || "—",
                      c.subjects.length ? c.subjects.join(", ") : <StateBadge key="s" state="not_entered" label="No subject yet" />,
                      c.batches ? `${c.publishedBatches} of ${c.batches} published` : "None",
                      c.fees ? `${c.approvedFees} of ${c.fees} approved` : "None",
                      <StateBadge key="a" state={c.isActive ? "active" : "hidden"} label={c.isActive ? "Shown" : "Hidden"} />,
                    ],
                  }))}
                />
              )}
            </Panel>
          </>
        )}
      </ReportStates>
    </>
  );
}

/* --- R4: batches and fees ------------------------------------------------------------- */

function BatchesFeesScreen() {
  const names = ["class", "programme", "board", "subject", "status"] as const;
  const filters = useFilters([...names]);
  const state = useReportApi<BatchesFeesFull>(`reports/batches-fees${filters.query ? `?${filters.query}` : ""}`);
  const date = (value: string | null) =>
    value
      ? new Date(`${value}T00:00:00`).toLocaleDateString("en-IN", { day: "numeric", month: "short", year: "numeric" })
      : "Not entered yet";
  return (
    <>
      <FilterBar label="Batches and fees" names={[...names]} filters={filters} statuses={BATCH_FEE_FILTER_LABELS} answer={state.data} />
      <ReportStates state={state} label="Loading batches and fees…">
        {(data) => (
          <>
            <Figures
              items={[
                { label: "Batches", value: data.counts.batches || "—", note: data.counts.batches ? undefined : "None to show" },
                { label: "Published batches", value: `${data.counts.publishedBatches} of ${data.counts.batches}`, note: `${data.counts.privateBatches} private` },
                { label: "Fees", value: data.counts.fees || "—", note: data.counts.fees ? undefined : "None to show" },
                { label: "Approved fees", value: `${data.counts.approvedFees} of ${data.counts.fees}`, note: `${data.counts.privateFees} private` },
              ]}
            />
            <Alert tone="info">
              A batch is shown on the website only when it is published, and a fee only when it is approved. Both are
              approved by a second person (two-person rule). This report changes nothing.
            </Alert>
            <Panel title="Batches" description={data.batches.length ? <StatusCounts counts={data.counts.batchesByStatus} labels={BATCH_STATUS_LABELS} /> : undefined}>
              {data.batches.length === 0 ? (
                <NoMatch filtered={filters.active} what="batches" />
              ) : (
                <Table
                  caption="Batches"
                  head={["Batch", "Course", "Academic year", "Status", "Published", "Dates", "Days and times", "Fees"]}
                  minWidth="58rem"
                  rows={data.batches.map((b) => ({
                    key: b.id,
                    cells: [
                      <span key="n">
                        {b.name}
                        {!b.isActive && <span className="ml-2 text-xs font-normal text-slate-text">(hidden)</span>}
                      </span>,
                      b.course,
                      b.academicYear,
                      <StateBadge key="s" state={b.status} label={BATCH_STATUS_LABELS[b.status]} />,
                      <PublicBadge key="p" value={b.isPublished} yes="Published" />,
                      b.startsOn || b.endsOn ? `${date(b.startsOn)} – ${date(b.endsOn)}` : <StateBadge key="d" state="not_entered" label="Not entered yet" />,
                      b.daysEntered ? "Entered" : <StateBadge key="t" state="not_entered" label="Not entered yet" />,
                      b.fees || "None",
                    ],
                  }))}
                />
              )}
            </Panel>
            <Panel title="Fees" description="Amounts exactly as entered.">
              {data.fees.length === 0 ? (
                <NoMatch filtered={filters.active} what="fees" />
              ) : (
                <Table
                  caption="Fees"
                  head={["Fee", "For", "Amount", "Period", "Approved"]}
                  minWidth="40rem"
                  rows={data.fees.map((f) => ({
                    key: f.id,
                    cells: [
                      <span key="n">
                        {f.label}
                        {!f.isActive && <span className="ml-2 text-xs font-normal text-slate-text">(hidden)</span>}
                      </span>,
                      `${f.linkedTo.type === "course" ? "Course" : "Batch"}: ${f.linkedTo.name}`,
                      <span key="a" className="tabular-nums">
                        {formatAmount(f.amount, f.currency)}
                      </span>,
                      PERIOD_LABELS[f.period],
                      <PublicBadge key="p" value={f.isApproved} yes="Approved" />,
                    ],
                  }))}
                />
              )}
            </Panel>
          </>
        )}
      </ReportStates>
    </>
  );
}

function PublicBadge({ value, yes }: { value: boolean; yes: string }) {
  return value ? <Badge tone="green">{yes}</Badge> : <Badge tone="navy">Private</Badge>;
}

/** Links between the academic reports, so related figures are one click away. */
export function AcademicLinks({ current }: { current: ReportKey }) {
  const links: [ReportKey, string][] = [
    ["academic-completeness", "Completeness"],
    ["class-offer", "Boards and subjects"],
    ["programmes-courses", "Programmes and courses"],
    ["batches-fees", "Batches and fees"],
  ];
  return (
    <nav aria-label="Academic reports" className="flex flex-wrap gap-2">
      {links.map(([key, text]) => (
        <Link
          key={key}
          href={`/admin/reports/${key}`}
          aria-current={key === current ? "page" : undefined}
          className={cn(
            "rounded-full border px-3 py-1.5 text-sm font-semibold",
            key === current ? "border-navy bg-navy text-white" : "border-line bg-white text-navy hover:border-navy/40",
          )}
        >
          {text}
        </Link>
      ))}
    </nav>
  );
}
