"use client";

import Link from "next/link";

import { Pending } from "@/components/admin/cms";
import { Alert, EmptyState, PageTitle } from "@/components/admin/ui";
import { RECORDS, useAcademics, type Offer, type ResourceKey } from "@/lib/admin/academics";
import { useAdminData } from "@/lib/admin/cms";
import { cn } from "@/lib/cn";

import { useMay } from "./parts";

const KEYS: ResourceKey[] = ["class-levels", ...RECORDS.map((spec) => spec.key)];

const card = cn(
  "admin-panel flex h-full flex-col gap-1 rounded-[var(--radius-card)] border border-line bg-white p-5 shadow-soft",
  "hover:border-navy/40 focus-visible:ring-4 focus-visible:ring-blue-bright/25 focus-visible:outline-none",
);

/** Start screen: the seven classes, all alike, and every kind of record. */
export function AcademicsModule() {
  const may = useMay();
  const { data, error } = useAcademics(KEYS);
  const offers = useAdminData<{ results: Offer[] }>("academics/offers");
  if (!may.view) return <Alert tone="error">You do not have access to academic records.</Alert>;
  return (
    <>
      <PageTitle
        title="Academic records"
        description="The facts about your classes, subjects, boards, courses and batches. Nothing here changes the public website."
      />
      {!data ? (
        <Pending error={error} label="Loading academic records…" />
      ) : (
        <>
          <section aria-labelledby="offer-heading" className="flex flex-col gap-3">
            <h2 id="offer-heading" className="font-display text-xl font-semibold text-navy">
              What each class offers
            </h2>
            {data["class-levels"]?.length ? (
              <ul className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
                {data["class-levels"].map((level) => {
                  const own = offers.data?.results.find((offer) => offer.classLevelId === level.id);
                  const count = (entries: { status: string }[]) => entries.filter((entry) => entry.status !== "not_offered").length;
                  const plural = (n: number, word: string) => `${n} ${word}${n === 1 ? "" : "s"}`;
                  return (
                    <li key={level.id}>
                      <Link href={`/admin/academics/classes/${level.number}`} className={card}>
                        <span className="font-display text-lg font-semibold text-navy">{level.label}</span>
                        <span className="text-sm text-slate-text">
                          {!own
                            ? (offers.error ?? "Loading…")
                            : own.boards.length || own.subjects.length
                              ? `${plural(count(own.subjects), "subject")}, ${plural(count(own.boards), "board")}`
                              : "Not entered yet"}
                        </span>
                      </Link>
                    </li>
                  );
                })}
              </ul>
            ) : (
              <EmptyState title="The classes are not set up yet" />
            )}
          </section>
          <section aria-labelledby="records-heading" className="flex flex-col gap-3">
            <h2 id="records-heading" className="font-display text-xl font-semibold text-navy">
              Records
            </h2>
            <ul className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
              {RECORDS.map((spec) => {
                const total = data[spec.key]?.length ?? 0;
                return (
                  <li key={spec.key}>
                    <Link href={`/admin/academics/${spec.key}`} className={card}>
                      <span className="flex items-baseline justify-between gap-2">
                        <span className="font-semibold text-navy">{spec.title}</span>
                        <span className="text-sm text-slate-text">{total || "Not entered yet"}</span>
                      </span>
                      <span className="text-sm text-slate-text">{spec.description}</span>
                    </Link>
                  </li>
                );
              })}
            </ul>
          </section>
        </>
      )}
    </>
  );
}
