"use client";

import Link from "next/link";
import { useCallback, useEffect, useMemo, useState, type ReactNode } from "react";

import { linkButton, Pending, primaryLink, StatusBadges } from "@/components/admin/cms";
import { HistoryPanel, ReviewPanel } from "@/components/admin/modules/PageWorkflow";
import { Differences } from "@/components/admin/release/Comparison";
import { Alert, Badge, EmptyState, PageTitle, Panel, SelectField } from "@/components/admin/ui";
import { adminApi, AdminApiError, formatDateTime } from "@/lib/admin/api";
import { sortPages, type PageRow, type RevisionRow } from "@/lib/admin/cms";
import type { Library } from "@/lib/admin/editor";
import { remember, type KnownImage } from "@/lib/admin/media";
import { compare, VERSION_KIND, wordsOf, type Report } from "@/lib/admin/release";
import { areaApi, areaLibrary, areaUrl, asDocument, groupOf, type Area, type AreaKey } from "@/lib/admin/site";

import { AreaPublish } from "./AreaPublish";
import { ADVICE, AreaPreviewLink, NotSetUp, previewUrl } from "./parts";
import { SearchOverview } from "./SearchOverview";

type AreaVersion = RevisionRow & { content: Area["content"]; images: Record<string, KnownImage> };
type Loaded = { area: Area; pages: PageRow[]; versions: RevisionRow[]; base: AreaVersion | null };

async function load(key: AreaKey, chosen: number | null): Promise<Loaded> {
  const api = areaApi(key);
  const [area, { results: versions }, pages] = await Promise.all([
    adminApi<Area>(api),
    adminApi<{ results: RevisionRow[] }>(`${api}/revisions`),
    adminApi<{ results: PageRow[] }>("cms/pages"),
  ]);
  const number = versions.some((row) => row.number === chosen) ? chosen : versions.find((row) => row.isLive)?.number;
  const base = number ? await adminApi<AreaVersion>(`${api}/revisions/${number}`) : null;
  remember({ ...base?.images, ...area.images });
  return { area, pages: sortPages(pages.results), versions, base };
}

/** One site-wide area: its status, review, publishing, changes and history. */
export function AreaRecordModule({ area: key, asked }: { area: AreaKey; asked: number | null }) {
  const [loaded, setLoaded] = useState<Loaded | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [chosen, setChosen] = useState(asked);
  const [round, setRound] = useState(0);
  const reload = useCallback(() => setRound((n) => n + 1), []);

  useEffect(() => {
    let alive = true;
    load(key, chosen)
      .then((next) => {
        if (!alive) return;
        setLoaded(next);
        setError(null);
      })
      .catch((problem) => {
        if (alive) setError(problem instanceof AdminApiError ? problem.message : "Please try again.");
      });
    return () => {
      alive = false;
    };
  }, [key, chosen, round]);

  const view = useMemo(() => {
    if (!loaded) return null;
    const { area, base } = loaded;
    const library = areaLibrary(area.parts);
    return { library, report: compare(library, base && asDocument(area.parts, base.content), asDocument(area.parts, area.content)) };
  }, [loaded]);
  if (!loaded || !view) return <Pending error={error && `This could not be opened. ${error}`} label="Loading…" />;

  const { area, pages, versions, base } = loaded;
  const api = areaApi(key);
  const menus = groupOf(key) === "menus";
  const since = base && (base.isLive ? "the published version" : `version ${base.number}`);
  return (
    <>
      <PageTitle
        title={area.title}
        description={area.description}
        actions={
          <>
            <Link href={menus ? "/admin/menus" : "/admin/settings"} className={linkButton}>
              {menus ? "All menus" : "All settings"}
            </Link>
            {area.isSaved && <AreaPreviewLink area={area} pages={pages} />}
            {area.mayEdit && area.setUp && (
              <Link href={`${areaUrl(key)}/edit`} className={primaryLink}>
                Edit {area.title.toLowerCase()}
              </Link>
            )}
          </>
        }
      />
      {error && <Alert tone="error">This screen could not be refreshed. {error}</Alert>}
      {!area.setUp && <NotSetUp />}
      {ADVICE[key] && <Alert tone="info">{ADVICE[key]}</Alert>}
      {area.review.state === "changes_requested" && area.review.comment && (
        <Alert tone="info" title="Changes requested">
          {area.review.comment}
        </Alert>
      )}

      <Panel>
        <dl className="grid gap-5 text-sm text-navy sm:grid-cols-3">
          <Fact label="Status">{area.isSaved ? <StatusBadges page={area} /> : <Badge tone="slate">Nothing saved yet</Badge>}</Fact>
          <Fact label="Last change">
            {area.updatedAt ? `${formatDateTime(area.updatedAt)}${area.updatedBy ? ` by ${area.updatedBy}` : ""}` : "None"}
          </Fact>
          <Fact label="Published">
            {area.publishedAt ? `${formatDateTime(area.publishedAt)}${area.publishedBy ? ` by ${area.publishedBy}` : ""}` : "Not published yet"}
          </Fact>
        </dl>
        {!area.mayEdit && (
          <p className="mt-4 text-sm text-slate-text">
            {area.superAdminOnly
              ? "Only a Super Admin can change this. You can look at it and compare versions."
              : "Your role can view this but not change it."}
          </p>
        )}
      </Panel>

      {area.isSaved && (
        <>
          <AreaPublish area={area} report={!base || base.isLive ? view.report : null} onChanged={reload} />
          <ReviewPanel page={area} api={api} mayEdit={area.mayEdit} mayPublish={area.mayPublish} onChanged={reload} />
          <Changes library={view.library} report={view.report} since={since}>
            {base && (
              <SelectField
                label="Compare the draft with"
                value={String(base.number)}
                onChange={(value) => setChosen(Number(value))}
                options={versions.map((row) => ({
                  value: String(row.number),
                  label: `Version ${row.number}: ${row.isLive ? "Published (live)" : VERSION_KIND[row.kind]}, ${formatDateTime(row.createdAt)}`,
                }))}
              />
            )}
          </Changes>
        </>
      )}
      {key === "search" && <SearchOverview area={area} />}
      {area.isSaved && (
        <HistoryPanel
          key={area.lockVersion}
          page={area}
          api={api}
          noun="area"
          previewUrl={(version) => previewUrl(area, pages, version)}
          compareUrl={(version) => `${areaUrl(key)}?with=${version}`}
          mayRestore={area.mayEdit}
          onChanged={reload}
        />
      )}
    </>
  );
}

function Fact({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="min-w-0">
      <dt className="text-xs font-semibold text-slate-text">{label}</dt>
      <dd className="mt-1.5 break-words">{children}</dd>
    </div>
  );
}

/** Every difference, and everything the draft says, part by part. `children`: the choice of version. */
function Changes({ library, report, since, children }: { library: Library; report: Report; since: string | null; children: ReactNode }) {
  return (
    <Panel
      title="What the draft says"
      description={
        !since
          ? "Nothing is published yet, so everything is new."
          : report.count
            ? `${report.count} part${report.count === 1 ? "" : "s"} changed since ${since}.`
            : `The draft is the same as ${since}.`
      }
    >
      <div className="flex flex-col gap-5">
        {children}
        {report.sections.map(({ section, state, differences }) => {
          const label = library.sectionTypes.find((part) => part.key === section.type)?.label ?? "";
          const words = wordsOf(library, section);
          return (
            <section key={section.id} aria-label={label} className="rounded-2xl border border-line p-4 sm:p-5">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h3 className="text-base font-bold text-navy">{label}</h3>
                <Badge tone={state === "same" ? "slate" : "navy"}>{{ new: "New", changed: "Changed", same: "No changes" }[state]}</Badge>
              </div>
              {differences.length > 0 && (
                <div className="mt-4">
                  <Differences items={differences} />
                </div>
              )}
              <details className="mt-4 rounded-xl border border-line bg-mist/40">
                <summary className="min-h-11 cursor-pointer rounded-xl px-4 py-3 text-sm font-semibold text-navy focus-visible:ring-4 focus-visible:ring-blue-bright/25 focus-visible:outline-none">
                  Everything in this part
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
                    <EmptyState title="Nothing is written here" />
                  )}
                </div>
              </details>
            </section>
          );
        })}
      </div>
    </Panel>
  );
}
