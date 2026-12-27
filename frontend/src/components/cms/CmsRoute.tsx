import type { Metadata } from "next";
import { Suspense, type ReactNode } from "react";

import { cmsMode } from "@/lib/cms/public";

import { CmsPage, cmsMetadata } from "./PublicSite";

/*
 * The 27 core routes of the public website (Phase 2D-3). With the master
 * switch off (the default) each route shows its own page and metadata,
 * exactly as before. With it on, the published CMS page at the same address.
 */

/** The page's title and description: from the CMS in CMS mode, else the route's own. */
export const metadataFor =
  (path: string, own: Metadata) =>
  async (): Promise<Metadata> =>
    cmsMode() ? cmsMetadata(path) : own;

/**
 * Holds one screen of empty space while a CMS page is still loading, so the
 * footer is never shown under the header and then pushed down when the page
 * arrives (Stage 10 Item 5, Fix A: that jump scored 0.54 CLS). Shown only
 * while loading; the loaded page replaces it.
 */
export function CmsPageLoading() {
  return <div aria-hidden="true" className="min-h-dvh" />;
}

/** The published CMS page in CMS mode, else the route's own page (``children``). */
export function CmsOr({ path, children }: { path: string; children: ReactNode }) {
  if (!cmsMode()) return children;
  return (
    <Suspense fallback={<CmsPageLoading />}>
      <CmsPage path={path} />
    </Suspense>
  );
}
