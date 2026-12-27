"use client";

import Link from "next/link";

import { Alert, EmptyState, Panel } from "@/components/admin/ui";
import { formatDateTime } from "@/lib/admin/api";
import {
  PHOTO_STATE_LABELS,
  REQUIREMENT_LABELS,
  TESTIMONIAL_FILTER_LABELS,
  TESTIMONIAL_STATUS_LABELS,
  useReportApi,
  type ReportKey,
  type TestimonialRequirement,
  type TestimonialsFull,
} from "@/lib/admin/reports";

import { FilterBar, Figures, ReportStates, StateBadge, StatusCounts, Table, useFilters, type FilterName } from "./parts";

/**
 * R9: testimonials and consent (Stage 5-6). Counts and testimonial references
 * only: never names, words or consent details, which stay on the
 * testimonial's own screen for the roles that may see them. Reads only.
 */
export const TESTIMONIAL_SCREENS: Partial<Record<ReportKey, () => React.JSX.Element>> = {
  "testimonials-consent": TestimonialsScreen,
};

const plural = (n: number, one: string, many = `${one}s`) => `${n} ${n === 1 ? one : many}`;
/** Badge colours: green is fine, gold needs a look, navy is closed, slate is neutral. */
const TONE: Record<string, string> = {
  published: "entered",
  consent_complete: "entered",
  draft: "not_entered",
  in_review: "partly",
  unpublished: "closed",
  archived: "closed",
  consent_incomplete: "partly",
  consent_withdrawn: "closed",
  review_due: "partly",
  possible_claim: "partly",
  has_photo: "hidden",
  on_pages: "hidden",
};

function TestimonialsScreen() {
  const names: FilterName[] = ["status"];
  const filters = useFilters(names);
  const state = useReportApi<TestimonialsFull>(`reports/testimonials-consent${filters.query ? `?${filters.query}` : ""}`);
  return (
    <>
      <FilterBar label="Testimonials and consent" names={names} filters={filters} statuses={TESTIMONIAL_FILTER_LABELS} answer={state.data} />
      <ReportStates state={state} label="Loading testimonials and consent…">
        {(data) => {
          const c = data.counts;
          const missing = (Object.keys(REQUIREMENT_LABELS) as TestimonialRequirement[]).filter((key) => c.missing[key] > 0);
          return (
            <>
              <Alert tone="info">
                This report shows counts and testimonial references only. Names, words and consent details are never in it, on
                screen, in the CSV file or when printed.
              </Alert>
              <Figures
                items={[
                  { label: "Testimonials", value: c.total, note: `${c.byStatus.published} published` },
                  { label: "Consent complete", value: c.consentComplete, note: `${c.consentIncomplete} incomplete` },
                  { label: "Consent withdrawn", value: c.consentWithdrawn, note: "Never shown again" },
                  {
                    label: "Consent review due",
                    value: c.reviewDue,
                    note: `Within ${data.reviewReminderDays} days; ${c.reviewOverdue} past the date. A reminder only.`,
                  },
                  { label: "Possible claims", value: c.possibleClaims, note: "Words to check before publishing" },
                  { label: "Photos shown", value: c.photos.shown, note: `${plural(c.photos.total, "photo")} chosen in all` },
                  { label: "Photos protected", value: c.photos.protected, note: "Archived or consent withdrawn" },
                  {
                    label: "On website pages",
                    value: c.pages.testimonialsOnPages,
                    note: `${c.pages.onLivePages} on live pages; ${c.pages.onPagesNotShown} not shown now`,
                  },
                ]}
              />
              <Panel title="By status">
                <StatusCounts counts={c.byStatus} labels={TESTIMONIAL_STATUS_LABELS} />
              </Panel>
              <Panel
                title="What publishing still needs"
                description={`${plural(c.notYetPublished, "testimonial")} not published and not archived; ${c.readyToPublish} have everything a second person needs to publish.`}
              >
                {missing.length === 0 ? (
                  <p className="text-sm text-slate-text">Nothing is missing.</p>
                ) : (
                  <dl className="grid gap-3 sm:grid-cols-2">
                    {missing.map((key) => (
                      <div key={key} className="flex items-baseline justify-between gap-3 rounded-xl border border-line bg-white px-4 py-3">
                        <dt className="text-sm text-navy">{REQUIREMENT_LABELS[key]}</dt>
                        <dd className="font-semibold text-navy tabular-nums">{c.missing[key]}</dd>
                      </div>
                    ))}
                  </dl>
                )}
              </Panel>
              <Panel
                title="Photos"
                description="A photo is shown only with a published testimonial with complete consent, and only while it is still an acceptable photo."
              >
                <dl className="grid grid-cols-2 gap-3 sm:grid-cols-4">
                  {(
                    [
                      ["shown", c.photos.shown],
                      ["not_shown", c.photos.notShown],
                      ["protected", c.photos.protected],
                      ["problem", c.photos.problem],
                    ] as const
                  ).map(([key, value]) => (
                    <div key={key} className="rounded-xl border border-line bg-white px-4 py-3">
                      <dt className="text-sm text-slate-text">{PHOTO_STATE_LABELS[key]}</dt>
                      <dd className="mt-1 font-display text-2xl font-semibold text-navy tabular-nums">{value}</dd>
                    </div>
                  ))}
                </dl>
              </Panel>
              <Panel
                title="Testimonials"
                description={
                  data.matching > data.shown
                    ? `The first ${data.shown} of ${data.matching}, newest first.`
                    : "Newest first, by reference. Open one on the Testimonials screen to see more."
                }
                actions={
                  <Link href="/admin/testimonials" className="text-sm font-semibold text-blue-bright hover:underline">
                    Open Testimonials
                  </Link>
                }
              >
                {data.testimonials.length === 0 ? (
                  c.total === 0 ? (
                    <EmptyState title="No testimonial has been added yet" />
                  ) : (
                    <EmptyState title="No testimonial matches this filter">Change or clear the filter to see more.</EmptyState>
                  )
                ) : (
                  <Table
                    caption="Testimonials by reference, with their consent, photo and page states"
                    head={["Reference", "Status", "Checks", "Photo", "Missing for publication", "Pages", "Last changed"]}
                    minWidth="56rem"
                    rows={data.testimonials.map((t) => ({
                      key: t.reference,
                      cells: [
                        <Link key="r" href={`/admin/testimonials/${t.reference}`} className="font-mono text-blue-bright hover:underline">
                          {t.reference}
                        </Link>,
                        <StateBadge key="s" state={TONE[t.status]} label={TESTIMONIAL_STATUS_LABELS[t.status]} />,
                        <span key="f" className="flex flex-wrap gap-1.5">
                          {t.states
                            .filter((s) => s !== t.status && s !== "has_photo" && s !== "on_pages")
                            .map((s) => (
                              <StateBadge key={s} state={TONE[s] ?? "slate"} label={TESTIMONIAL_FILTER_LABELS[s]} />
                            ))}
                        </span>,
                        t.photo ? PHOTO_STATE_LABELS[t.photo] : "No photo",
                        t.missing.length ? t.missing.map((m) => REQUIREMENT_LABELS[m]).join("; ") : "—",
                        t.pages
                          ? `${plural(t.pages, "page")}${t.livePages ? `, ${t.livePages} live` : ""}${t.shownNow ? "" : " (not shown now)"}`
                          : "—",
                        formatDateTime(t.updatedAt),
                      ],
                    }))}
                  />
                )}
              </Panel>
            </>
          );
        }}
      </ReportStates>
    </>
  );
}
