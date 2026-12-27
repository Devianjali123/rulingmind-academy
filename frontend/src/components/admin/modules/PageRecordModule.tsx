"use client";

import Link from "next/link";
import type { ReactNode } from "react";

import { LastChange, linkButton, Pending, PreviewLink, primaryLink, StatusBadges } from "@/components/admin/cms";
import { BoardPageWarning } from "@/components/admin/academics/BoardPages";
import { HistoryPanel, ReviewPanel } from "@/components/admin/modules/PageWorkflow";
import { ManagePage } from "@/components/admin/release/ManagePage";
import { Alert, Badge, EmptyState, PageTitle, Panel } from "@/components/admin/ui";
import { formatDateTime } from "@/lib/admin/api";
import { KIND_LABEL, useAdminData, type PageRecord } from "@/lib/admin/cms";
import { useAdminSession } from "@/lib/admin/session";

/** One page's own record: status, sections, review and history. Content is changed in the editor. */
export function PageRecordModule({ id }: { id: string }) {
  const { session } = useAdminSession();
  const { data: page, error, reload } = useAdminData<PageRecord>(`cms/pages/${/^\d{1,9}$/.test(id) ? id : 0}`);
  if (!page) return <Pending error={error && `This page could not be opened. ${error}`} label="Loading page…" />;

  const permissions = session.state === "authenticated" ? session.user.permissions : null;
  const isClass = page.kind === "class";
  const count = page.sections.length;
  return (
    <>
      <PageTitle
        title={page.title}
        description={`${KIND_LABEL[page.kind]} at ${page.path}`}
        actions={
          <>
            <Link href={isClass ? "/admin/classes" : "/admin/pages"} className={linkButton}>
              {isClass ? "All classes" : "All pages"}
            </Link>
            <PreviewLink page={page} />
            <Link href={`/admin/pages/${page.id}/review`} className={linkButton}>
              {permissions?.publishContent ? "Review and publish" : "Compare changes"}
            </Link>
            {permissions?.editContent && (
              <Link href={`/admin/pages/${page.id}/edit`} className={primaryLink}>
                Edit {isClass ? page.title : "page"}
              </Link>
            )}
          </>
        }
      />

      {page.kind === "board" && typeof page.classLevel === "number" && <BoardPageWarning pageId={page.id} />}
      {page.review.state === "changes_requested" && page.review.comment && (
        <Alert tone="info" title="Changes requested">
          {page.review.comment}
        </Alert>
      )}
      {page.problems.length > 0 && (
        <Alert tone="error" title="This page cannot be published until these problems are fixed">
          <ul className="list-disc pl-5">
            {page.problems.map((problem) => (
              <li key={`${problem.path} ${problem.message}`}>{problem.message}</li>
            ))}
          </ul>
        </Alert>
      )}

      <Panel>
        <dl className="grid gap-5 sm:grid-cols-2 lg:grid-cols-4">
          <Fact label="Status">
            <StatusBadges page={page} />
          </Fact>
          <Fact label="Last change">
            <LastChange page={page} />
          </Fact>
          <Fact label="Published">{page.publishedAt ? formatDateTime(page.publishedAt) : "Not published yet"}</Fact>
          <Fact label="Page">{page.isSystem ? "Core page" : "Custom page"}</Fact>
        </dl>
      </Panel>

      <Panel
        title={`${count} section${count === 1 ? "" : "s"}`}
        description="In the order they appear on the page."
      >
        {count ? (
          <ol className="divide-y divide-line">
            {page.sections.map((section, index) => (
              <li key={section.id} className="flex items-center gap-4 py-3 first:pt-0 last:pb-0">
                <span aria-hidden="true" className="w-6 shrink-0 text-right text-sm text-slate-text tabular-nums">
                  {index + 1}
                </span>
                <div className="flex min-w-0 flex-1 flex-wrap items-center justify-between gap-x-4 gap-y-1.5">
                  <div className="min-w-0">
                    <p className="text-sm font-semibold text-navy">{section.heading || section.typeLabel}</p>
                    <p className="text-xs text-slate-text">{section.typeLabel}</p>
                  </div>
                  <span className="flex flex-wrap gap-1.5">
                    {!section.visible && <Badge tone="slate">Hidden</Badge>}
                    <Badge tone={section.wording === "approved" ? "green" : "gold"}>
                      {section.wording === "approved" ? "Wording approved" : "Draft wording"}
                    </Badge>
                  </span>
                </div>
              </li>
            ))}
          </ol>
        ) : (
          <EmptyState title="This page has no sections yet" />
        )}
      </Panel>

      {permissions && (
        <ReviewPanel
          page={page}
          api={`cms/pages/${page.id}`}
          mayEdit={permissions.editContent}
          mayPublish={permissions.publishContent}
          onChanged={reload}
        />
      )}
      {permissions && !page.isSystem && (permissions.managePages || permissions.publishContent) && (
        <ManagePage key={`manage-${page.lockVersion}`} page={page} permissions={permissions} onChanged={reload} />
      )}
      <HistoryPanel
        key={page.lockVersion}
        page={page}
        api={`cms/pages/${page.id}`}
        previewUrl={(version) => `/admin/preview/${page.id}?version=${version}`}
        compareUrl={(version) => `/admin/pages/${page.id}/review?with=${version}`}
        mayRestore={permissions?.editContent ?? false}
        onChanged={reload}
      />
    </>
  );
}

function Fact({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="min-w-0">
      <dt className="text-xs font-semibold text-slate-text">{label}</dt>
      <dd className="mt-1.5 text-sm text-navy">{children}</dd>
    </div>
  );
}
