"use client";

import Link from "next/link";
import { useCallback, useEffect, useMemo, useState } from "react";

import { linkButton, Pending, PreviewLink, StatusBadges } from "@/components/admin/cms";
import { FormFieldsNotice } from "@/components/admin/forms/FormFieldsNotice";
import { ReviewPanel } from "@/components/admin/modules/PageWorkflow";
import { Alert, PageTitle, Panel, SelectField } from "@/components/admin/ui";
import { adminApi, AdminApiError, formatDateTime } from "@/lib/admin/api";
import type { RevisionRow } from "@/lib/admin/cms";
import type { EditablePage, Library } from "@/lib/admin/editor";
import { remember } from "@/lib/admin/media";
import { compare, usualBase, VERSION_KIND, type Checks, type Version } from "@/lib/admin/release";
import { useAdminSession } from "@/lib/admin/session";

import { Comparison } from "./Comparison";
import { PublishPanel } from "./PublishPanel";

type Loaded = { page: EditablePage; checks: Checks; versions: RevisionRow[]; library: Library; base: Version | null };

async function load(pageId: string, chosen: number | null): Promise<Loaded> {
  const url = `cms/pages/${pageId}`;
  const [page, checks, { results: versions }, library] = await Promise.all([
    adminApi<EditablePage>(url),
    adminApi<Checks>(`${url}/checks`),
    adminApi<{ results: RevisionRow[] }>(`${url}/revisions`),
    adminApi<Library>("cms/section-types"),
  ]);
  const number = versions.some((row) => row.number === chosen) ? chosen : usualBase(versions);
  const base = number === null ? null : await adminApi<Version>(`${url}/revisions/${number}`);
  remember({ ...base?.images, ...page.images });
  return { page, checks, versions, library, base };
}

/** Compare the draft with an earlier version, approve wording section by section, and publish. */
export function PageReviewModule({ id, asked }: { id: string; asked: number | null }) {
  const { session } = useAdminSession();
  const [loaded, setLoaded] = useState<Loaded | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [chosen, setChosen] = useState<number | null>(asked);
  const [round, setRound] = useState(0);
  const reload = useCallback(() => setRound((n) => n + 1), []);
  const pageId = /^\d{1,9}$/.test(id) ? id : "0";

  useEffect(() => {
    let alive = true;
    load(pageId, chosen)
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
  }, [pageId, chosen, round]);

  const report = useMemo(() => loaded && compare(loaded.library, loaded.base?.content ?? null, loaded.page.content), [loaded]);
  if (!loaded || !report) return <Pending error={error && `This page could not be opened. ${error}`} label="Loading review…" />;

  const { page, checks, versions, library, base } = loaded;
  const permissions = session.state === "authenticated" ? session.user.permissions : null;
  const since =
    base && (base.isLive ? "the published version" : base.kind === "import" ? "the original website content" : `version ${base.number}`);
  return (
    <>
      <PageTitle
        title={`Review ${page.title}`}
        description={`${page.path}. Only this page is reviewed and published here.`}
        actions={
          <>
            <Link href={`/admin/pages/${page.id}`} className={linkButton}>
              Page record
            </Link>
            <PreviewLink page={page} />
            {permissions?.editContent && (
              <Link href={`/admin/pages/${page.id}/edit`} className={linkButton}>
                Edit
              </Link>
            )}
          </>
        }
      />
      {error && <Alert tone="error">This screen could not be refreshed. {error}</Alert>}
      <Panel>
        <div className="grid items-end gap-5 lg:grid-cols-[1fr_1.4fr]">
          <div className="flex min-w-0 flex-col gap-2 text-sm text-slate-text">
            <StatusBadges page={page} />
            <p role="status">
              {!since
                ? "This page has no earlier version to compare with, so everything is new."
                : report.count
                  ? `${report.count} part${report.count === 1 ? "" : "s"} of the page changed since ${since}.`
                  : `The draft is the same as ${since}.`}
            </p>
          </div>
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
        </div>
      </Panel>
      <FormFieldsNotice draft={page.content} base={base?.content ?? null} since={since} />
      <PublishPanel
        page={page}
        checks={checks}
        report={!base || base.number === usualBase(versions) ? report : null}
        mayPublish={permissions?.publishContent ?? false}
        onChanged={reload}
      />
      {permissions && (
        <ReviewPanel
          page={page}
          api={`cms/pages/${page.id}`}
          mayEdit={permissions.editContent}
          mayPublish={permissions.publishContent}
          onChanged={reload}
        />
      )}
      <Comparison
        page={page}
        library={library}
        report={report}
        since={since}
        mayApprove={permissions?.approveWording ?? false}
        onChanged={reload}
      />
    </>
  );
}
