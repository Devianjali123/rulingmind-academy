"use client";

import Link from "next/link";

import { LastChange, linkButton, Pending, PreviewLink, primaryLink, StatusBadges } from "@/components/admin/cms";
import { PageTitle } from "@/components/admin/ui";
import { useAdminData, type ClassRow } from "@/lib/admin/cms";
import { useAdminSession } from "@/lib/admin/session";
import { cn } from "@/lib/cn";

/**
 * Classes 6–12. All seven use exactly the same row: no class is larger,
 * highlighted or marked differently. Each links to its own page record and editor.
 */
export function ClassesModule() {
  const { session } = useAdminSession();
  const mayEdit = session.state === "authenticated" && session.user.permissions.editContent;
  const { data, error } = useAdminData<{ results: ClassRow[] }>("cms/classes");
  return (
    <>
      <PageTitle
        title="Classes 6–12"
        description="Each class has its own page and its own content. Changing one class never changes another."
      />
      {!data ? (
        <Pending error={error} label="Loading classes…" />
      ) : (
        <ul className="flex flex-col gap-3">
          {data.results.map((row) => (
            <ClassItem key={row.number} row={row} mayEdit={mayEdit} />
          ))}
        </ul>
      )}
    </>
  );
}

function ClassItem({ row, mayEdit }: { row: ClassRow; mayEdit: boolean }) {
  const { page } = row;
  return (
    <li
      className={cn(
        "grid grid-cols-[auto_minmax(0,1fr)] items-center gap-x-4 gap-y-3 rounded-[var(--radius-card)] border border-line",
        "bg-white p-4 shadow-soft sm:gap-x-5 sm:px-5",
        "lg:grid-cols-[auto_minmax(0,1.3fr)_minmax(0,1fr)_minmax(0,1.2fr)_auto]",
      )}
    >
      <span
        aria-hidden="true"
        className="grid size-14 place-items-center rounded-2xl bg-navy font-display text-2xl font-semibold text-gold-light"
      >
        {row.number}
      </span>
      <div className="min-w-0">
        <h2 className="font-display text-lg font-semibold text-navy">{row.name}</h2>
        <p className="text-sm break-words text-slate-text">
          {[row.programme && `${row.programme} programme`, page?.path].filter(Boolean).join(", ")}
        </p>
      </div>
      {page ? (
        <>
          <div className="col-span-2 flex flex-wrap items-center gap-x-3 gap-y-1 lg:col-span-1 lg:block">
            <StatusBadges page={page} />
            <p className="text-sm text-slate-text lg:mt-1">
              {page.sectionCount} sections
              {page.draftWordingCount > 0 && `, ${page.draftWordingCount} with draft wording`}
            </p>
          </div>
          <p className="col-span-2 min-w-0 text-sm text-slate-text lg:col-span-1">
            <LastChange page={page} />
          </p>
          <div className="col-span-2 flex gap-2 *:flex-1 lg:col-span-1">
            <Link href={`/admin/pages/${page.id}`} className={linkButton}>
              <span>
                Open<span className="sr-only"> {row.name}</span>
              </span>
            </Link>
            <PreviewLink page={page} />
            {mayEdit && (
              <Link href={`/admin/pages/${page.id}/edit`} className={primaryLink}>
                <span>
                  Edit<span className="sr-only"> {row.name}</span>
                </span>
              </Link>
            )}
          </div>
        </>
      ) : (
        <p className="col-span-2 text-sm text-slate-text lg:col-span-3">This class has no page record yet.</p>
      )}
    </li>
  );
}
