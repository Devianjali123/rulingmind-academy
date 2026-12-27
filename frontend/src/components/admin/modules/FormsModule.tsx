"use client";

import Link from "next/link";

import { LastChange, linkButton, Pending, PreviewLink, primaryLink, StatusBadges } from "@/components/admin/cms";
import { Alert, PageTitle } from "@/components/admin/ui";
import { useAdminData, type FormRow } from "@/lib/admin/cms";
import { useAdminSession } from "@/lib/admin/session";
import { cn } from "@/lib/cn";

/**
 * Forms: a shortcut to the six website forms. Each form is part of its own page
 * and is edited in the existing page editor (wording and the managed choice
 * lists). Its field list (order, optional fields, additional fields) has its own
 * screen, where only a Super Admin changes the draft (Form Field Manager). The
 * server checks every field. Whether forms are open is a server setting: shown
 * here, never changed here.
 */
export function FormsModule() {
  const { session } = useAdminSession();
  const mayEdit = session.state === "authenticated" && session.user.permissions.editContent;
  const mayChangeFields = mayEdit && session.state === "authenticated" && session.user.role?.key === "super_admin";
  const { data, error } = useAdminData<{ formsEnabled: boolean; results: FormRow[] }>("cms/forms");
  return (
    <>
      <PageTitle
        title="Forms"
        description="Wording, choice lists and fields of the six website forms. The server checks every field."
      />
      {!data ? (
        <Pending error={error} label="Loading forms…" />
      ) : (
        <>
          <div className="mb-4">
            {data.formsEnabled ? (
              <Alert tone="info" title="Online forms are switched ON.">
                Visitors can send the forms. This is a server setting and cannot be changed in the Admin Console.
              </Alert>
            ) : (
              <Alert tone="info" title="Online forms are switched OFF.">
                Visitors see the “not open yet” message and no form can be sent. This is a server setting and cannot be
                changed in the Admin Console.
              </Alert>
            )}
          </div>
          <p className="mb-4 text-sm text-slate-text">
            In each form you can change the labels, help text and messages, and the topic and callback-time lists. A
            Super Admin can also change the order of the fields, switch optional fields off and add up to eight
            additional fields. Changes are published through the normal review by a second person.
          </p>
          <ul className="flex flex-col gap-3">
            {data.results.map((row) => (
              <FormItem key={row.form} row={row} mayEdit={mayEdit} mayChangeFields={mayChangeFields} />
            ))}
          </ul>
        </>
      )}
    </>
  );
}

function FormItem({ row, mayEdit, mayChangeFields }: { row: FormRow; mayEdit: boolean; mayChangeFields: boolean }) {
  const { page } = row;
  return (
    <li
      className={cn(
        "grid grid-cols-1 items-center gap-x-4 gap-y-3 rounded-[var(--radius-card)] border border-line",
        "bg-white p-4 shadow-soft sm:gap-x-5 sm:px-5",
        "lg:grid-cols-[minmax(0,1.3fr)_minmax(0,1fr)_minmax(0,1.2fr)_auto]",
      )}
    >
      <div className="min-w-0">
        <h2 className="font-display text-lg font-semibold text-navy">{row.title}</h2>
        {page && <p className="text-sm break-words text-slate-text">{page.path}</p>}
      </div>
      {page ? (
        <>
          <div className="flex flex-wrap items-center gap-x-3 gap-y-1 lg:block">
            <StatusBadges page={page} />
            <p className="text-sm text-slate-text lg:mt-1">
              {page.sectionCount} sections
              {page.draftWordingCount > 0 && `, ${page.draftWordingCount} with draft wording`}
            </p>
          </div>
          <div className="min-w-0 text-sm text-slate-text">
            <p>
              <LastChange page={page} />
            </p>
            {!page.inDraft && <p className="mt-1">The draft of this page no longer holds the form.</p>}
            {row.otherPages > 0 && (
              <p className="mt-1">
                This form is also on {row.otherPages} other {row.otherPages === 1 ? "page" : "pages"}. The first
                published one is used.
              </p>
            )}
          </div>
          <div className="flex flex-col gap-2 sm:flex-row sm:*:flex-1 lg:flex-col xl:flex-row">
            <Link href={`/admin/pages/${page.id}`} className={linkButton}>
              <span>
                Open<span className="sr-only"> {row.title}</span>
              </span>
            </Link>
            <PreviewLink page={page} />
            <Link href={`/admin/forms/${row.form}/fields`} className={linkButton}>
              <span>
                {mayChangeFields ? "Manage fields" : "View fields"}
                <span className="sr-only"> of {row.title}</span>
              </span>
            </Link>
            {mayEdit && (
              <Link href={`/admin/pages/${page.id}/edit`} className={primaryLink}>
                <span>
                  Edit wording and choices<span className="sr-only"> of {row.title}</span>
                </span>
              </Link>
            )}
          </div>
        </>
      ) : (
        <p className="text-sm text-slate-text lg:col-span-3">No page has this form yet.</p>
      )}
    </li>
  );
}
