import "server-only";

import { cache } from "react";

import type { PageContent, SharedRecords } from "./document";
import type { SiteContent } from "./site";

/**
 * The public website's link to the CMS (Phase 2D-3).
 *
 * MASTER SWITCH (decision W4): the website shows CMS content only when the
 * server is started with ACADEMY_PUBLIC_CMS=on. Anything else, including no
 * value at all, keeps the website exactly as it is, with its words from
 * src/content. It is read when a page is built: after changing it, build and
 * start the website again. It stays OFF until the owner approves otherwise.
 *
 * In CMS mode every page asks Django at the moment of the request
 * (no cache, W2), so unpublishing and consent withdrawal show at once. There
 * is no fallback to the website files: an area or page that is not published
 * is simply not shown (W12).
 */
export const cmsMode = () => process.env.ACADEMY_PUBLIC_CMS === "on";

const BACKEND = (process.env.BACKEND_INTERNAL_URL ?? "http://127.0.0.1:8000").replace(/\/+$/, "");

/** A published page as the public API sends it: no draft, no hidden parts, no internal details. */
export type PublicPage = Omit<PageContent, "title" | "shared"> & { shared: SharedRecords };
export type PublicSite = SiteContent & {
  /** False while the header, the footer or Website details are not published. */
  ready: boolean;
  missing: string[];
  /** Paths of the published pages: only these may be linked to (W10). */
  pages: string[];
  search: { defaults: { titleEnding: string; description: string } } | null;
};

async function read(url: string) {
  // Never cached by Next.js: every request asks again (W2).
  const response = await fetch(`${BACKEND}${url}`, { cache: "no-store", headers: { Accept: "application/json" } });
  if (response.status === 404) return null;
  if (!response.ok) throw new Error(`The website content could not be loaded (${response.status}).`);
  return response.json();
}

/** Once per request, shared by the layout and the page. */
export const publicSite = cache(async (): Promise<PublicSite> => {
  const site = (await read("/api/public/site/")) as PublicSite | null;
  if (!site) throw new Error("The website content could not be loaded.");
  return site;
});

export const publicPage = cache(async (path: string): Promise<PageContent | null> => {
  const page = (await read(`/api/public/pages/?path=${encodeURIComponent(path)}`)) as PublicPage | null;
  // The Admin Console name of a page is not public; the designs do not use it.
  return page ? { ...page, title: "", live: true } : null;
});
