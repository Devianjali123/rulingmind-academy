"use client";

import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { useState } from "react";

import { LastChange, Pending, StatusBadges } from "@/components/admin/cms";
import { NewPage } from "@/components/admin/release/NewPage";
import { AdminButton, EmptyState, PageTitle, Panel, SelectField, TextField } from "@/components/admin/ui";
import {
  isStatus,
  KIND_LABEL,
  KIND_ORDER,
  sortPages,
  STATUS_LABEL,
  statusesOf,
  useAdminData,
  type PageRow,
} from "@/lib/admin/cms";
import { useAdminSession } from "@/lib/admin/session";

/** Every website page, searchable and filterable. The list is small, so filtering needs no extra requests. */
export function PagesModule() {
  const asked = useSearchParams().get("status");
  // Following another dashboard link starts again with that link's filter.
  return <PageList key={asked} initialStatus={isStatus(asked) ? asked : ""} />;
}

function PageList({ initialStatus }: { initialStatus: string }) {
  const { data, error } = useAdminData<{ results: PageRow[] }>("cms/pages");
  const { session } = useAdminSession();
  const mayCreate = session.state === "authenticated" && session.user.permissions.managePages;
  const [search, setSearch] = useState("");
  const [kind, setKind] = useState("");
  const [status, setStatus] = useState(initialStatus);

  const pages = sortPages(data?.results ?? []);
  const wanted = search.trim().toLowerCase();
  const shown = pages.filter(
    (page) =>
      (!wanted || page.title.toLowerCase().includes(wanted) || page.path.includes(wanted)) &&
      (!kind || page.kind === kind) &&
      (!status || statusesOf(page).some((item) => item === status)),
  );
  const filtered = Boolean(wanted || kind || status);
  const clear = () => {
    setSearch("");
    setKind("");
    setStatus("");
  };

  return (
    <>
      <PageTitle
        title="Website pages"
        description="Every page of the website, with its address and current status."
        actions={mayCreate && data && <NewPage pages={data.results} />}
      />
      <Panel>
        <div role="search" aria-label="Website pages" className="grid gap-4 sm:grid-cols-2 lg:grid-cols-[2fr_1fr_1fr]">
          <TextField
            label="Search"
            value={search}
            onChange={setSearch}
            placeholder="Page name or address"
            autoComplete="off"
            className="sm:col-span-2 lg:col-span-1"
          />
          <SelectField
            label="Page type"
            value={kind}
            onChange={setKind}
            options={[
              { value: "", label: "All types" },
              ...KIND_ORDER.filter((key) => pages.some((page) => page.kind === key)).map((key) => ({
                value: key,
                label: KIND_LABEL[key],
              })),
            ]}
          />
          <SelectField
            label="Status"
            value={status}
            onChange={setStatus}
            options={[
              { value: "", label: "All statuses" },
              ...Object.entries(STATUS_LABEL).map(([value, label]) => ({ value, label })),
            ]}
          />
        </div>
      </Panel>

      {!data ? (
        <Pending error={error} label="Loading pages…" />
      ) : (
        <Panel
          title={filtered ? `${shown.length} of ${pages.length} pages` : `${pages.length} pages`}
          actions={
            filtered ? (
              <AdminButton tone="ghost" onClick={clear}>
                Clear filters
              </AdminButton>
            ) : undefined
          }
        >
          <p role="status" className="sr-only">
            {shown.length} pages shown
          </p>
          {shown.length ? (
            <PageTable pages={shown} />
          ) : (
            <EmptyState title={pages.length ? "No page matches these filters" : "There are no pages yet"}>
              {pages.length > 0 && "Try another word, or clear the filters."}
            </EmptyState>
          )}
        </Panel>
      )}
    </>
  );
}

/** A table on wide screens; the same rows stack on phones. */
function PageTable({ pages }: { pages: PageRow[] }) {
  const { session } = useAdminSession();
  const mayEdit = session.state === "authenticated" && session.user.permissions.editContent;
  return (
    <div className="-mx-5 sm:-mx-6">
      <table className="admin-table w-full text-left text-sm max-md:block">
        <thead className="max-md:sr-only">
          <tr className="border-b border-line text-xs font-semibold text-slate-text">
            <th scope="col" className="px-6 pb-2.5">
              Page
            </th>
            <th scope="col" className="px-3 pb-2.5">
              Type
            </th>
            <th scope="col" className="px-3 pb-2.5">
              Status
            </th>
            <th scope="col" className="px-6 pb-2.5">
              Last change
            </th>
            {mayEdit && (
              <th scope="col" className="pr-6 pb-2.5">
                <span className="sr-only">Edit</span>
              </th>
            )}
          </tr>
        </thead>
        <tbody className="max-md:block">
          {pages.map((page) => (
            <tr
              key={page.id}
              className="border-b border-line/70 last:border-0 max-md:flex max-md:flex-wrap max-md:items-center max-md:gap-x-3 max-md:gap-y-1.5 max-md:px-5 max-md:py-3.5"
            >
              <th scope="row" className="px-6 py-3 font-normal max-md:w-full max-md:p-0">
                <Link
                  href={`/admin/pages/${page.id}`}
                  className="font-semibold text-navy hover:text-blue-bright hover:underline"
                >
                  {page.title}
                </Link>
                <span className="block text-xs break-all text-slate-text">{page.path}</span>
              </th>
              <td className="px-3 py-3 text-slate-text max-md:p-0">{KIND_LABEL[page.kind]}</td>
              <td className="px-3 py-3 max-md:p-0">
                <StatusBadges page={page} />
              </td>
              <td className="max-w-[16rem] px-6 py-3 text-slate-text max-md:w-full max-md:p-0 max-md:text-xs">
                <LastChange page={page} />
              </td>
              {mayEdit && (
                <td className="py-3 pr-6 text-right max-md:w-full max-md:p-0 max-md:text-left">
                  <Link
                    href={`/admin/pages/${page.id}/edit`}
                    className="inline-flex min-h-10 items-center rounded-lg border border-gold/60 bg-gold/[0.08] px-3.5 font-semibold text-navy hover:bg-gold/20 focus-visible:ring-4 focus-visible:ring-blue-bright/25 focus-visible:outline-none"
                  >
                    Edit<span className="sr-only"> {page.title}</span>
                  </Link>
                </td>
              )}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
