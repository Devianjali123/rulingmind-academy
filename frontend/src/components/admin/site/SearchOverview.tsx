"use client";

import Link from "next/link";
import { useState } from "react";

import { Alert, Badge, EmptyState, Panel } from "@/components/admin/ui";
import { searchSamples, type Area } from "@/lib/admin/site";

/** How every page may look in a search engine, with missing and too long texts. */
export function SearchOverview({ area }: { area: Area }) {
  const [onlyRemarks, setOnlyRemarks] = useState(false);
  const samples = searchSamples(area.content, area.pages ?? []);
  const withRemarks = samples.filter((page) => page.remarks.length > 0);
  const shown = onlyRemarks ? withRemarks : samples;
  return (
    <>
      <Alert tone="info" title="Locked: the whole website is hidden from search engines">
        This stays locked until the website is launched with the owner&apos;s approval. Nothing on this screen opens the website to search engines.
      </Alert>
      <Panel
        title="Search results of every page"
        description="A sample made from the saved drafts. Search engines may shorten or change it. The title and description of a page are edited with the page."
      >
        <label className="mb-4 flex min-h-11 w-fit cursor-pointer items-center gap-2 text-sm font-semibold text-navy">
          <input
            type="checkbox"
            checked={onlyRemarks}
            onChange={(event) => setOnlyRemarks(event.target.checked)}
            className="size-5 accent-navy"
          />
          Only pages with something to improve ({withRemarks.length} of {samples.length})
        </label>
        {shown.length ? (
          <ul className="grid gap-4 xl:grid-cols-2">
            {shown.map((page) => (
              <li key={page.id} className="flex min-w-0 flex-col gap-3 rounded-2xl border border-line p-4">
                <div className="min-w-0">
                  <p className="text-xs break-all text-slate-text">{page.path}</p>
                  <p className="mt-0.5 text-base font-semibold break-words text-blue-bright">{page.shownTitle || "(no title)"}</p>
                  <p className="mt-1 text-sm break-words text-slate-text">{page.shownDescription || "(no description)"}</p>
                </div>
                <div className="mt-auto flex flex-wrap items-center gap-2">
                  {page.hidden && <Badge tone="slate">Kept out of search engines</Badge>}
                  {page.remarks.map((text) => (
                    <Badge key={text} tone="gold">
                      {text}
                    </Badge>
                  ))}
                  <Link
                    href={`/admin/pages/${page.id}`}
                    className="ml-auto inline-flex min-h-10 items-center text-sm font-semibold text-blue-bright hover:underline"
                  >
                    <span>
                      Open page<span className="sr-only"> {page.title}</span>
                    </span>
                  </Link>
                </div>
              </li>
            ))}
          </ul>
        ) : (
          <EmptyState title={onlyRemarks ? "Nothing to improve" : "There are no pages yet"} />
        )}
      </Panel>
    </>
  );
}
